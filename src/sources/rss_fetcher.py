"""RSS 统一抓取器：抓取 RSS/Atom feed 并以统一格式存入 raw_contents 表。"""

from calendar import timegm
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import feedparser
import httpx
from dateutil import parser as dateutil_parser
from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source
from src.schemas.source import FeedsConfigFile, FetchType
from src.sources.sync import DEFAULT_YAML_PATH

HTTP_TIMEOUT = httpx.Timeout(connect=30.0, read=30.0, write=10.0, pool=10.0)
USER_AGENT = "ai-post/0.1 (+https://github.com/ai-post)"


@dataclass
class FetchResult:
    """RSS 抓取汇总结果。"""

    total_sources: int = 0
    success_sources: int = 0
    failed_sources: int = 0
    new_items: int = 0
    skipped_items: int = 0
    errors: list[str] = field(default_factory=list)


def _load_rss_urls_from_yaml(yaml_path: Path) -> set[str]:
    """从 YAML 配置中提取 fetch_type='rss' 的源 URL 集合。"""
    import yaml

    with open(yaml_path) as f:
        raw = yaml.safe_load(f)
    config = FeedsConfigFile.model_validate(raw)
    return {s.url for s in config.sources if s.fetch_type == FetchType.rss}


def _get_rss_sources(
    session: Session,
    rss_urls: set[str],
    source_ids: list[int] | None = None,
) -> list[Source]:
    """查询 enabled=true 且 URL 在 RSS 集合中的源；可选按 source_ids 精确过滤。"""
    stmt = select(Source).where(Source.enabled.is_(True), Source.url.in_(rss_urls))
    if source_ids is not None:
        stmt = stmt.where(Source.id.in_(source_ids))
    return list(session.execute(stmt).scalars().all())


def _get_http_proxy() -> str | None:
    """Return HTTP proxy if available, preferring it over SOCKS to avoid SSL issues."""
    import os

    return os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")


def _fetch_feed_xml(url: str) -> str:
    """使用 httpx 同步拉取 feed XML 内容。"""
    proxy = _get_http_proxy()
    kwargs: dict = {
        "timeout": HTTP_TIMEOUT,
        "headers": {"User-Agent": USER_AGENT},
        "follow_redirects": True,
    }
    # Only override proxy when HTTP proxy is available;
    # otherwise let httpx auto-detect from environment.
    if proxy:
        kwargs["proxy"] = proxy
    with httpx.Client(**kwargs) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text


def _parse_published_at(entry: dict) -> tuple[datetime | None, str | None]:
    """解析 entry 的发布时间，返回 (aware_datetime, raw_string)。"""
    raw_str: str | None = None

    if hasattr(entry, "published_parsed") and entry.published_parsed:
        raw_str = entry.get("published", "")
        try:
            ts = timegm(entry.published_parsed)
            return datetime.fromtimestamp(ts, tz=UTC), raw_str
        except (OverflowError, ValueError, OSError):
            pass

    if hasattr(entry, "updated_parsed") and entry.updated_parsed:
        raw_str = entry.get("updated", raw_str)
        try:
            ts = timegm(entry.updated_parsed)
            return datetime.fromtimestamp(ts, tz=UTC), raw_str
        except (OverflowError, ValueError, OSError):
            pass

    for key in ("published", "updated"):
        val = entry.get(key)
        if val:
            raw_str = val
            try:
                dt = dateutil_parser.parse(val)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                return dt.astimezone(UTC), raw_str
            except (ValueError, OverflowError):
                pass

    return None, raw_str


def _extract_content_text(entry: dict) -> str:
    """按优先级提取正文：content > summary > description。"""
    if entry.get("content"):
        parts = entry["content"]
        if isinstance(parts, list) and parts:
            return parts[0].get("value", "")

    if entry.get("summary"):
        return entry["summary"]

    if entry.get("description"):
        return entry["description"]

    return ""


def _parse_entries(feed: feedparser.FeedParserDict, source: Source, feed_xml_url: str) -> list[dict]:
    """将 feedparser 条目转换为统一字段字典列表。"""
    items: list[dict] = []
    for entry in feed.entries:
        url = entry.get("link", "")
        if not url:
            logger.warning("跳过无 URL 条目: source={} title={}", source.name, entry.get("title", "N/A"))
            continue

        published_at, published_raw = _parse_published_at(entry)
        content_text = _extract_content_text(entry)
        if not content_text:
            logger.warning("条目 content_text 为空: url={}", url)

        items.append(
            {
                "source_id": source.id,
                "title": entry.get("title", ""),
                "url": url,
                "content_text": content_text,
                "author": entry.get("author"),
                "published_at": published_at,
                "raw_metadata": {
                    "feed_title": feed.feed.get("title", ""),
                    "entry_id": entry.get("id", ""),
                    "source_url": feed_xml_url,
                    "fetched_at": datetime.now(UTC).isoformat(),
                    "published_raw": published_raw,
                },
                "status": RawContentStatus.fetched,
            }
        )
    return items


def _save_items(session: Session, items: list[dict]) -> tuple[int, int]:
    """批量入库，URL 去重。返回 (new_count, skipped_count)。"""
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


def _update_source_success(session: Session, source: Source) -> None:
    source.success_count += 1
    source.last_success_at = datetime.now(UTC)


def _update_source_failure(session: Session, source: Source) -> None:
    source.fail_count += 1


def fetch_rss_sources(
    session: Session | None = None,
    source_ids: list[int] | None = None,
    yaml_path: str | None = None,
) -> FetchResult:
    """RSS 统一抓取入口。

    Args:
        session: SQLAlchemy session。None 时自动创建。
        source_ids: 可选，精确指定要抓取的 source ID 列表。
        yaml_path: YAML 配置路径，默认 feeds_config.yaml。
    """
    result = FetchResult()
    path = Path(yaml_path) if yaml_path else DEFAULT_YAML_PATH

    rss_urls = _load_rss_urls_from_yaml(path)
    logger.info("从 YAML 加载到 {} 个 RSS 源 URL", len(rss_urls))

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        sources = _get_rss_sources(session, rss_urls, source_ids)
        result.total_sources = len(sources)
        logger.info("待抓取 RSS 源: {} 个", result.total_sources)

        for source in sources:
            try:
                logger.info("抓取 RSS: {} ({})", source.name, source.url)
                xml_content = _fetch_feed_xml(source.url)
                feed = feedparser.parse(xml_content)

                if feed.bozo and feed.bozo_exception:
                    logger.warning(
                        "feedparser bozo 警告: source={} exception={}",
                        source.name,
                        feed.bozo_exception,
                    )

                items = _parse_entries(feed, source, source.url)
                new_count, skipped_count = _save_items(session, items)

                _update_source_success(session, source)
                result.success_sources += 1
                result.new_items += new_count
                result.skipped_items += skipped_count

                logger.info(
                    "完成: {} — 新增={}, 跳过={}",
                    source.name,
                    new_count,
                    skipped_count,
                )

            except Exception as exc:
                _update_source_failure(session, source)
                result.failed_sources += 1
                error_msg = f"{source.name}: {type(exc).__name__}: {exc}"
                result.errors.append(error_msg)
                logger.error("抓取失败: {}", error_msg)

        if own_session:
            session.commit()

        logger.info(
            "RSS 抓取完成: 源={}/{}, 新增={}, 跳过={}, 失败={}",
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
    """CLI 入口：python -m src.sources.rss_fetcher"""
    import argparse

    parser = argparse.ArgumentParser(description="RSS 统一抓取器")
    parser.add_argument("--yaml-path", type=str, default=None, help="feeds_config.yaml 路径")
    parser.add_argument("--source-ids", type=int, nargs="*", default=None, help="指定 source ID 列表")
    args = parser.parse_args()

    result = fetch_rss_sources(yaml_path=args.yaml_path, source_ids=args.source_ids)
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
