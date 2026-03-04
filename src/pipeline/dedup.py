"""跨源去重模块：对 raw_contents 表中 status=fetched 的记录执行 URL 精确去重和标题相似度去重。"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from loguru import logger
from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus

_TRACKING_PARAM_PREFIXES = ("utm_", "ref", "source", "campaign", "fbclid", "gclid")
_COMMON_TITLE_PREFIXES = re.compile(
    r"^(breaking:\s*|update:\s*|exclusive:\s*|just in:\s*)",
    re.IGNORECASE,
)
_WHITESPACE = re.compile(r"\s+")
_PUNCTUATION_RE = re.compile(r"[^\w\s]", re.UNICODE)


@dataclass
class DedupResult:
    """去重执行结果。"""

    total_candidates: int = 0
    url_duplicates: int = 0
    title_duplicates: int = 0
    deduplicated_count: int = 0
    kept_count: int = 0
    errors: list[str] = field(default_factory=list)


def normalize_url(raw_url: str) -> str:
    """URL 归一化：统一 scheme/host 大小写、去尾部 /、移除追踪参数。"""
    parsed = urlparse(raw_url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"

    params_dict = parse_qs(parsed.query, keep_blank_values=True)
    filtered_items = [
        (k, v)
        for k, v in params_dict.items()
        if not any(k.lower().startswith(prefix) for prefix in _TRACKING_PARAM_PREFIXES)
    ]
    # Ensure deterministic canonical URL regardless of query parameter order.
    filtered_items.sort(key=lambda item: item[0])
    sorted_filtered = {k: sorted(v) for k, v in filtered_items}
    sorted_query = urlencode(sorted_filtered, doseq=True) if sorted_filtered else ""

    return urlunparse((scheme, netloc, path, parsed.params, sorted_query, ""))


def normalize_title(title: str) -> str:
    """标题预处理：lowercase、去标点、折叠空白、移除通用前后缀。"""
    text = title.lower()
    text = unicodedata.normalize("NFKC", text)
    text = _COMMON_TITLE_PREFIXES.sub("", text)
    text = _PUNCTUATION_RE.sub(" ", text)
    text = _WHITESPACE.sub(" ", text).strip()
    return text


def _mark_deduplicated(
    session: Session,
    record: RawContent,
    reason: str,
    canonical_id: int,
    similarity_score: float | None = None,
) -> None:
    """将记录标记为 deduplicated，并写入 ContentEvent。"""
    record.status = RawContentStatus.deduplicated

    metadata: dict = {
        "reason": reason,
        "canonical_id": canonical_id,
    }
    if similarity_score is not None:
        metadata["similarity_score"] = round(similarity_score, 2)

    event = ContentEvent(
        entity_type="raw_content",
        entity_id=record.id,
        from_status="fetched",
        to_status="deduplicated",
        event_metadata=metadata,
    )
    session.add(event)


def _dedup_by_url(session: Session, candidates: list[RawContent]) -> int:
    """URL 精确去重：按归一化 URL 分组，保留每组最早 fetched_at 的记录。"""
    url_groups: dict[str, list[RawContent]] = {}
    for rc in candidates:
        norm = normalize_url(rc.url)
        url_groups.setdefault(norm, []).append(rc)

    deduped = 0
    for norm_url, group in url_groups.items():
        if len(group) < 2:
            continue
        group.sort(key=lambda r: (r.fetched_at, r.id))
        canonical = group[0]
        for dup in group[1:]:
            if dup.status != RawContentStatus.fetched:
                continue
            _mark_deduplicated(session, dup, "url_exact", canonical.id)
            deduped += 1

    return deduped


def _dedup_by_title(
    session: Session,
    candidates: list[RawContent],
    threshold: float,
    time_window_hours: int,
) -> int:
    """标题相似度去重：在时间窗口内比较归一化标题，达到阈值则标记重复。"""
    active = [c for c in candidates if c.status == RawContentStatus.fetched]
    if len(active) < 2:
        return 0

    active.sort(key=lambda r: (r.fetched_at, r.id))
    window = timedelta(hours=time_window_hours)
    deduped = 0

    for i, current in enumerate(active):
        if current.status != RawContentStatus.fetched:
            continue
        norm_current = normalize_title(current.title)
        if not norm_current:
            continue

        for j in range(i + 1, len(active)):
            later = active[j]
            if later.status != RawContentStatus.fetched:
                continue
            if later.fetched_at - current.fetched_at > window:
                # active is sorted by fetched_at, so later records will only be farther away.
                break

            norm_later = normalize_title(later.title)
            if not norm_later:
                continue

            score = fuzz.token_set_ratio(norm_current, norm_later)
            if score >= threshold:
                _mark_deduplicated(session, later, "title_similarity", current.id, score)
                deduped += 1

    return deduped


def deduplicate_raw_contents(
    session: Session | None = None,
    threshold: float | None = None,
    source_ids: list[int] | None = None,
) -> DedupResult:
    """跨源去重入口函数。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理事务。
        threshold: 标题相似度阈值（0-100）。None 时从 settings 读取。
        source_ids: 可选，仅处理指定 source_id 的记录。
    """
    settings = get_settings()
    if threshold is None:
        threshold = settings.dedup_title_similarity_threshold
    time_window_hours = settings.dedup_time_window_hours
    if not 0 <= threshold <= 100:
        raise ValueError(f"threshold must be within [0, 100], got {threshold}")
    if time_window_hours <= 0:
        raise ValueError(f"dedup_time_window_hours must be > 0, got {time_window_hours}")

    result = DedupResult()

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(RawContent).where(RawContent.status == RawContentStatus.fetched)
        if source_ids is not None:
            stmt = stmt.where(RawContent.source_id.in_(source_ids))

        candidates = list(session.execute(stmt).scalars().all())
        result.total_candidates = len(candidates)

        if not candidates:
            logger.info("无待去重记录 (status=fetched)")
            return result

        logger.info("去重候选: {} 条 (status=fetched)", result.total_candidates)

        result.url_duplicates = _dedup_by_url(session, candidates)
        logger.info("URL 精确去重: {} 条", result.url_duplicates)

        result.title_duplicates = _dedup_by_title(session, candidates, threshold, time_window_hours)
        logger.info("标题相似去重: {} 条 (阈值={}, 窗口={}h)", result.title_duplicates, threshold, time_window_hours)

        result.deduplicated_count = result.url_duplicates + result.title_duplicates
        result.kept_count = result.total_candidates - result.deduplicated_count

        if own_session:
            session.commit()

        logger.info(
            "去重完成: 候选={}, 去重={}, 保留={} (URL={}, 标题={})",
            result.total_candidates,
            result.deduplicated_count,
            result.kept_count,
            result.url_duplicates,
            result.title_duplicates,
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
    """CLI 入口：python -m src.pipeline.dedup"""
    import argparse

    parser = argparse.ArgumentParser(description="跨源去重")
    parser.add_argument("--threshold", type=float, default=None, help="标题相似度阈值 (0-100)")
    parser.add_argument("--source-ids", type=int, nargs="*", default=None, help="指定 source ID 列表")
    args = parser.parse_args()

    result = deduplicate_raw_contents(threshold=args.threshold, source_ids=args.source_ids)
    logger.info(
        "去重汇总: 候选={}, 去重={}, 保留={}, URL重复={}, 标题重复={}, 错误={}",
        result.total_candidates,
        result.deduplicated_count,
        result.kept_count,
        result.url_duplicates,
        result.title_duplicates,
        len(result.errors),
    )


if __name__ == "__main__":
    main()
