"""HN Algolia API 抓取器：抓取 Hacker News 高分 AI 相关帖子并以统一格式存入 raw_contents 表。"""

import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
import yaml
from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source
from src.schemas.source import FeedsConfigFile, FetchType
from src.sources.rss_fetcher import FetchResult
from src.sources.sync import DEFAULT_YAML_PATH

HTTP_TIMEOUT = httpx.Timeout(connect=30.0, read=60.0, write=10.0, pool=10.0)
USER_AGENT = "ai-post/0.1 (+https://github.com/ai-post)"
HN_ALGOLIA_SEARCH_URL = "https://hn.algolia.com/api/v1/search"
HN_ITEM_URL_TEMPLATE = "https://news.ycombinator.com/item?id={object_id}"

DEFAULT_SEARCH_QUERIES = ["AI", "LLM", "GPT", "machine learning", "artificial intelligence"]
DEFAULT_MIN_POINTS = 50
DEFAULT_HITS_PER_PAGE = 50
SEARCH_DELAY_SECONDS = 1.0

_HN_ALLOWED_HOSTS = {"hacker-news.firebaseio.com", "hn.algolia.com", "news.ycombinator.com"}


def _load_hn_urls_from_yaml(yaml_path: Path) -> set[str]:
    """从 YAML 配置中提取 fetch_type='api' 且 URL 匹配 HN 域名的源 URL 集合。"""
    with open(yaml_path) as f:
        raw = yaml.safe_load(f)
    config = FeedsConfigFile.model_validate(raw)
    urls: set[str] = set()
    for source in config.sources:
        if source.fetch_type != FetchType.api:
            continue
        host = (urlparse(source.url).hostname or "").lower()
        if host in _HN_ALLOWED_HOSTS:
            urls.add(source.url)
    return urls


def _get_hn_sources(
    session: Session,
    hn_urls: set[str],
    source_ids: list[int] | None = None,
) -> list[Source]:
    """查询 enabled=true 且 URL 在 HN 集合中的源。"""
    stmt = select(Source).where(Source.enabled.is_(True), Source.url.in_(hn_urls))
    if source_ids is not None:
        stmt = stmt.where(Source.id.in_(source_ids))
    return list(session.execute(stmt).scalars().all())


def _fetch_hn_search(client: httpx.Client, query: str, min_points: int, hits_per_page: int) -> dict:
    """调用 HN Algolia API 搜索端点，返回 JSON 响应。"""
    params = {
        "query": query,
        "tags": "story",
        "numericFilters": f"points>{min_points}",
        "hitsPerPage": hits_per_page,
    }
    resp = client.get(HN_ALGOLIA_SEARCH_URL, params=params)
    resp.raise_for_status()
    return resp.json()


def _parse_published_at(created_at_str: str | None) -> datetime | None:
    """解析 HN Algolia API 的 ISO 8601 时间字符串为 UTC aware datetime。"""
    if not created_at_str:
        return None
    try:
        dt = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
        return dt.astimezone(UTC)
    except (ValueError, OverflowError):
        logger.warning("无法解析时间: {}", created_at_str)
        return None


def _build_item_url(hit: dict) -> str:
    """构造条目 URL：优先使用 hit['url']，为空则构造 HN item URL。"""
    url = hit.get("url")
    if url:
        return url
    return HN_ITEM_URL_TEMPLATE.format(object_id=hit["objectID"])


def _map_hit_to_item(hit: dict, source: Source, search_query: str) -> dict:
    """将 HN Algolia API 的 hit 映射为统一的 RawContent 字段字典。"""
    object_id = hit.get("objectID", "")
    hn_url = HN_ITEM_URL_TEMPLATE.format(object_id=object_id)
    url = _build_item_url(hit)

    return {
        "source_id": source.id,
        "title": hit.get("title", ""),
        "url": url,
        "content_text": hit.get("story_text") or "",
        "author": hit.get("author"),
        "published_at": _parse_published_at(hit.get("created_at")),
        "raw_metadata": {
            "points": hit.get("points"),
            "num_comments": hit.get("num_comments"),
            "objectID": object_id,
            "hn_url": hn_url,
            "source_url": source.url,
            "fetched_at": datetime.now(UTC).isoformat(),
            "search_query": search_query,
        },
        "status": RawContentStatus.fetched,
    }


def _fetch_all_queries(
    client: httpx.Client,
    queries: list[str],
    min_points: int,
    hits_per_page: int,
) -> list[tuple[dict, str]]:
    """执行多关键词搜索，按 objectID 去重，返回 (hit, query) 列表。"""
    seen_ids: set[str] = set()
    results: list[tuple[dict, str]] = []

    for i, query in enumerate(queries):
        if i > 0:
            time.sleep(SEARCH_DELAY_SECONDS)

        logger.info("搜索 HN: query={!r}, min_points={}", query, min_points)
        data = _fetch_hn_search(client, query, min_points, hits_per_page)
        hits = data.get("hits", [])
        logger.info("搜索结果: query={!r}, hits={}", query, len(hits))

        for hit in hits:
            oid = hit.get("objectID", "")
            if oid and oid not in seen_ids:
                seen_ids.add(oid)
                results.append((hit, query))

    # AC 要求按 points 排序，这里在合并去重后做统一降序排序。
    results.sort(key=lambda row: row[0].get("points") or 0, reverse=True)
    return results


def _save_items(session: Session, items: list[dict]) -> tuple[int, int]:
    """批量入库，URL 去重。返回 (new_count, skipped_count)。"""
    if not items:
        return 0, 0

    new_count = 0
    skipped_count = 0

    urls = [item["url"] for item in items]
    existing_urls_result = session.execute(select(RawContent.url).where(RawContent.url.in_(urls)))
    existing_urls = {row[0] for row in existing_urls_result}

    for item in items:
        if item["url"] in existing_urls:
            skipped_count += 1
            continue

        rc = RawContent(**item)
        session.add(rc)
        session.flush()

        event = ContentEvent(
            entity_type="raw_content",
            entity_id=rc.id,
            from_status=None,
            to_status=RawContentStatus.fetched,
        )
        session.add(event)
        new_count += 1
        existing_urls.add(item["url"])

    return new_count, skipped_count


def _update_source_success(source: Source) -> None:
    source.success_count += 1
    source.last_success_at = datetime.now(UTC)


def _update_source_failure(source: Source) -> None:
    source.fail_count += 1


def fetch_hn_sources(
    session: Session | None = None,
    source_ids: list[int] | None = None,
    yaml_path: str | None = None,
) -> FetchResult:
    """HN Algolia API 抓取入口。

    Args:
        session: SQLAlchemy session。None 时自动创建。
        source_ids: 可选，精确指定要抓取的 source ID 列表。
        yaml_path: YAML 配置路径，默认 feeds_config.yaml。
    """
    result = FetchResult()
    path = Path(yaml_path) if yaml_path else DEFAULT_YAML_PATH

    hn_urls = _load_hn_urls_from_yaml(path)
    logger.info("从 YAML 加载到 {} 个 HN 源 URL", len(hn_urls))

    if not hn_urls:
        logger.warning("YAML 中未找到 HN 类型源")
        return result

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        sources = _get_hn_sources(session, hn_urls, source_ids)
        result.total_sources = len(sources)
        logger.info("待抓取 HN 源: {} 个", result.total_sources)

        for source in sources:
            try:
                logger.info("抓取 HN: {} ({})", source.name, source.url)

                import os
                proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
                client_kwargs: dict = {
                    "timeout": HTTP_TIMEOUT,
                    "headers": {"User-Agent": USER_AGENT},
                    "follow_redirects": True,
                }
                if proxy:
                    client_kwargs["proxy"] = proxy
                with httpx.Client(**client_kwargs) as client:
                    hit_query_pairs = _fetch_all_queries(
                        client,
                        DEFAULT_SEARCH_QUERIES,
                        DEFAULT_MIN_POINTS,
                        DEFAULT_HITS_PER_PAGE,
                    )

                items = [_map_hit_to_item(hit, source, query) for hit, query in hit_query_pairs]
                new_count, skipped_count = _save_items(session, items)

                _update_source_success(source)
                result.success_sources += 1
                result.new_items += new_count
                result.skipped_items += skipped_count

                logger.info(
                    "完成: {} — 新增={}, 跳过={}, 搜索命中={}",
                    source.name,
                    new_count,
                    skipped_count,
                    len(hit_query_pairs),
                )

            except httpx.HTTPStatusError as exc:
                _update_source_failure(source)
                result.failed_sources += 1
                status_code = exc.response.status_code if exc.response is not None else "N/A"
                if status_code == 429:
                    error_msg = f"{source.name}: 速率限制 (HTTP 429)"
                    logger.warning(
                        "HN API 速率限制: source={} status_code={} message={}",
                        source.name,
                        status_code,
                        str(exc),
                    )
                else:
                    error_msg = f"{source.name}: HTTP {status_code}: {exc}"
                    logger.error(
                        "HN API 请求失败: source={} status_code={} message={}",
                        source.name,
                        status_code,
                        str(exc),
                    )
                result.errors.append(error_msg)
                logger.error("抓取失败: {}", error_msg)

            except Exception as exc:
                _update_source_failure(source)
                result.failed_sources += 1
                error_msg = f"{source.name}: {type(exc).__name__}: {exc}"
                result.errors.append(error_msg)
                logger.error("抓取失败: {}", error_msg)

        if own_session:
            session.commit()

        logger.info(
            "HN 抓取完成: 源={}/{}, 新增={}, 跳过={}, 失败={}",
            result.success_sources,
            result.total_sources,
            result.new_items,
            result.skipped_items,
            result.failed_sources,
        )
        return result

    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def main() -> None:
    """CLI 入口：python -m src.sources.hn_fetcher"""
    import argparse

    parser = argparse.ArgumentParser(description="HN Algolia API 抓取器")
    parser.add_argument("--yaml-path", type=str, default=None, help="feeds_config.yaml 路径")
    parser.add_argument("--source-ids", type=int, nargs="*", default=None, help="指定 source ID 列表")
    args = parser.parse_args()

    result = fetch_hn_sources(yaml_path=args.yaml_path, source_ids=args.source_ids)
    logger.info(
        "抓取汇总: 总源={}, 成功={}, 失败={}, 新增={}, 跳过={}",
        result.total_sources,
        result.success_sources,
        result.failed_sources,
        result.new_items,
        result.skipped_items,
    )
    for err in result.errors:
        logger.error("错误: {}", err)


if __name__ == "__main__":
    main()
