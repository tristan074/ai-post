"""话题聚类模块：将 status=fetched 的 RawContent 聚类为 Topic。"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.topic import Topic, TopicStatus
from src.llm.provider import Message, get_llm


@dataclass
class ClusterResult:
    """聚类执行结果。"""

    candidate_count: int = 0
    topic_count: int = 0
    updated_count: int = 0
    event_count: int = 0
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


def _chunk_records(records: list[RawContent], batch_size: int) -> list[list[RawContent]]:
    return [records[i : i + batch_size] for i in range(0, len(records), batch_size)]


def _build_cluster_messages(
    batch: list[RawContent], min_confidence: float, content_max_chars: int = 500
) -> list[Message]:
    batch_payload = [
        {
            "id": item.id,
            "title": item.title,
            "content_text": item.content_text[:content_max_chars],
            "source_id": item.source_id,
            "published_at": item.published_at.isoformat() if item.published_at else None,
        }
        for item in batch
    ]
    schema_hint = {
        "clusters": [
            {
                "content_ids": [1, 2],
                "confidence": 0.93,
                "reason": "同一事件不同媒体报道",
            }
        ]
    }
    return [
        Message(
            role="system",
            content=(
                "你是新闻事件聚类器。只输出合法 JSON，不要输出 markdown，不要输出解释。"
                "仅当置信度 >= min_confidence 时才返回聚类。"
            ),
        ),
        Message(
            role="user",
            content=(
                f"min_confidence={min_confidence}\n"
                f"输入记录:\n{json.dumps(batch_payload, ensure_ascii=False)}\n"
                f"输出 schema 示例:\n{json.dumps(schema_hint, ensure_ascii=False)}"
            ),
        ),
    ]


def _extract_json(raw_text: str) -> str:
    """Strip markdown code fences if present."""
    import re

    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", raw_text, re.DOTALL)
    return m.group(1).strip() if m else raw_text.strip()


def _parse_cluster_output(raw_text: str, batch_ids: set[int]) -> list[dict]:
    payload = json.loads(_extract_json(raw_text))
    clusters = payload.get("clusters", [])
    if not isinstance(clusters, list):
        raise ValueError("clusters must be a list")

    normalized: list[dict] = []
    for item in clusters:
        if not isinstance(item, dict):
            continue
        content_ids = item.get("content_ids")
        confidence = item.get("confidence", 1.0)
        if not isinstance(content_ids, list):
            continue
        ids: list[int] = []
        for cid in content_ids:
            try:
                parsed = int(cid)
            except (ValueError, TypeError):
                continue
            if parsed in batch_ids:
                ids.append(parsed)
        if not ids:
            continue
        normalized.append(
            {
                "content_ids": sorted(set(ids)),
                "confidence": float(confidence),
                "reason": str(item.get("reason", "clustered_by_llm")),
            }
        )
    return normalized


def cluster_raw_contents(
    session: Session | None = None,
    min_cluster_size: int = 2,
    source_ids: list[int] | None = None,
) -> ClusterResult:
    """聚类入口函数。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理事务。
        min_cluster_size: 最小聚类规模，小于该值的簇将被忽略。
        source_ids: 可选，仅处理指定 source_id 的记录。

    Note:
        聚类仅在同一 batch 内进行（batch_size 由 settings.cluster_batch_size 控制）。
        跨 batch 的相似内容不会被归入同一 Topic。增大 batch_size 可缓解此限制，
        但需权衡 LLM token 用量。
    """
    settings = get_settings()
    batch_size = settings.cluster_batch_size
    min_confidence = settings.cluster_min_confidence
    if min_cluster_size < 2:
        raise ValueError(f"min_cluster_size must be >= 2, got {min_cluster_size}")
    if batch_size <= 0:
        raise ValueError(f"cluster_batch_size must be > 0, got {batch_size}")
    if not 0 <= min_confidence <= 1:
        raise ValueError(f"cluster_min_confidence must be within [0, 1], got {min_confidence}")

    content_max_chars = settings.cluster_content_max_chars
    result = ClusterResult()
    llm = get_llm()

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = (
            select(RawContent)
            .where(RawContent.status == RawContentStatus.fetched)
            .order_by(RawContent.fetched_at.asc(), RawContent.id.asc())
        )
        if source_ids is not None:
            stmt = stmt.where(RawContent.source_id.in_(source_ids))

        candidates = list(session.execute(stmt).scalars().all())
        result.candidate_count = len(candidates)
        if not candidates:
            logger.info("无待聚类记录 (status=fetched)")
            return result

        by_id = {item.id: item for item in candidates}
        consumed_ids: set[int] = set()
        batch_id_prefix = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        batches = _chunk_records(candidates, batch_size)

        for idx, batch in enumerate(batches, start=1):
            batch_uuid = f"{batch_id_prefix}-{idx}-{uuid4().hex[:8]}"
            messages = _build_cluster_messages(batch, min_confidence=min_confidence, content_max_chars=content_max_chars)
            batch_ids = {item.id for item in batch}
            try:
                response = llm.complete(messages, call_type="cluster", content_ref=f"cluster-batch:{batch_uuid}")
                clusters = _parse_cluster_output(response.content, batch_ids=batch_ids)
            except Exception as exc:  # noqa: BLE001
                error = f"batch={batch_uuid} parse_or_llm_error={exc}"
                result.errors.append(error)
                result.error_count += 1
                logger.warning("聚类批次失败: {}", error)
                continue

            for cluster in clusters:
                if cluster["confidence"] < min_confidence:
                    continue
                ids = [cid for cid in cluster["content_ids"] if cid not in consumed_ids]
                if len(ids) < min_cluster_size:
                    continue

                records = [by_id[cid] for cid in ids]
                source_count = len({item.source_id for item in records})
                topic = Topic(
                    consensus_score=cluster["confidence"],
                    source_count=source_count,
                    heat_signals={"llm_reason": cluster["reason"]},
                    status=TopicStatus.scored,
                )
                session.add(topic)
                session.flush()

                for item in records:
                    topic.raw_contents.append(item)
                    item.status = RawContentStatus.clustered
                    session.add(
                        ContentEvent(
                            entity_type="raw_content",
                            entity_id=item.id,
                            from_status="fetched",
                            to_status="clustered",
                            event_metadata={
                                "topic_id": topic.id,
                                "reason": "cluster_assigned",
                                "cluster_batch_id": batch_uuid,
                            },
                        )
                    )
                    consumed_ids.add(item.id)
                    result.updated_count += 1
                    result.event_count += 1

                result.topic_count += 1

        # Keep external session mode observable within the same transaction.
        session.flush()
        if own_session:
            session.commit()

        non_clustered = result.candidate_count - result.updated_count
        logger.info(
            "聚类完成: 候选={}, 成簇={}, 已更新={}, 未成簇={}, 事件={}, 异常={}",
            result.candidate_count,
            result.topic_count,
            result.updated_count,
            non_clustered,
            result.event_count,
            result.error_count,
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
    """CLI 入口：python -m src.pipeline.clustering"""
    parser = argparse.ArgumentParser(description="话题聚类")
    parser.add_argument("--min-cluster-size", type=int, default=2, help="最小聚类规模")
    parser.add_argument("--source-ids", type=int, nargs="*", default=None, help="指定 source ID 列表")
    args = parser.parse_args()

    result = cluster_raw_contents(min_cluster_size=args.min_cluster_size, source_ids=args.source_ids)
    logger.info(
        "聚类汇总: 候选={}, 话题数={}, 状态更新={}, 事件数={}, 异常数={}",
        result.candidate_count,
        result.topic_count,
        result.updated_count,
        result.event_count,
        result.error_count,
    )


if __name__ == "__main__":
    main()
