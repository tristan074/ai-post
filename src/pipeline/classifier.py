"""热/温自动分类模块：基于共识评分将 Topic 分为 hot 和 warm。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.db.models.content_event import ContentEvent
from src.db.models.topic import Topic, TopicClassification, TopicStatus

TIMELINESS_HOURS = 24
LIST_CHOICES = ("all", "hot", "warm")


@dataclass
class ClassifyResult:
    """分类执行结果。"""

    classified_count: int = 0
    hot_count: int = 0
    warm_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


def _is_timely(topic: Topic, hours: int = TIMELINESS_HOURS) -> bool:
    """判断 Topic 关联的 raw_content 是否有在指定小时内发布的。"""
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    for rc in topic.raw_contents:
        if rc.published_at is not None:
            pub = rc.published_at
            if pub.tzinfo is None:
                pub = pub.replace(tzinfo=UTC)
            if pub >= cutoff:
                return True
    return False


def classify_topics(session: Session | None = None, force: bool = False) -> ClassifyResult:
    """分类入口函数。

    基于 consensus_score 与配置阈值比较，将 scored 状态的 Topic
    标记为 hot 或 warm，并更新 status 为 classified。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理事务。
        force: True 时重新分类已 classified 的 Topic。
    """
    settings = get_settings()
    hot_threshold = settings.hot_score_threshold
    warm_threshold = settings.warm_score_threshold
    result = ClassifyResult()

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        if force:
            stmt = select(Topic).where(Topic.status.in_([TopicStatus.scored, TopicStatus.classified]))
        else:
            stmt = select(Topic).where(
                Topic.status.in_([TopicStatus.scored, TopicStatus.classified]),
            )

        all_topics = list(session.execute(stmt).scalars().all())

        if not force:
            topics: list[Topic] = all_topics
        else:
            topics = []
            for t in all_topics:
                if t.status == TopicStatus.classified:
                    pass
                topics.append(t)

        if not topics:
            logger.info("无待分类话题")
            return result

        topic_ids = [t.id for t in topics]
        existing_classified_events = {
            event.entity_id
            for event in session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.to_status == "classified",
                    ContentEvent.entity_id.in_(topic_ids),
                )
            )
            .scalars()
            .all()
        }

        for topic in topics:
            try:
                if not force and topic.status == TopicStatus.classified:
                    result.skipped_count += 1
                    continue
                if topic.summary_zh is None:
                    result.skipped_count += 1
                    logger.debug("跳过未摘要话题: topic_id={}", topic.id)
                    continue

                score = topic.consensus_score
                timely = _is_timely(topic)

                if score >= hot_threshold:
                    classification = TopicClassification.hot
                elif score >= warm_threshold and timely:
                    classification = TopicClassification.hot
                else:
                    classification = TopicClassification.warm

                from_status = topic.status.value
                topic.classification = classification
                topic.status = TopicStatus.classified

                if topic.id not in existing_classified_events:
                    session.add(
                        ContentEvent(
                            entity_type="topic",
                            entity_id=topic.id,
                            from_status=from_status,
                            to_status="classified",
                            event_metadata={
                                "classification": classification.value,
                                "consensus_score": topic.consensus_score,
                            },
                        )
                    )
                    existing_classified_events.add(topic.id)

                result.classified_count += 1
                if classification == TopicClassification.hot:
                    result.hot_count += 1
                else:
                    result.warm_count += 1
            except Exception as exc:  # noqa: BLE001
                error = f"topic_id={topic.id} classify_error={exc}"
                result.errors.append(error)
                result.error_count += 1
                logger.warning("话题分类失败: {}", error)

        session.flush()
        if own_session:
            session.commit()

        logger.info(
            "分类完成: 已分类={}, hot={}, warm={}, 跳过={}, 异常={}",
            result.classified_count,
            result.hot_count,
            result.warm_count,
            result.skipped_count,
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


def list_classified_topics(
    session: Session,
    classification: str | None = None,
) -> list[dict]:
    """查询已分类话题列表。

    Args:
        session: SQLAlchemy session。
        classification: 过滤分类（hot/warm/None=全部），按 consensus_score 降序。

    Returns:
        dict 列表，含 topic_id, classification, consensus_score, source_count, summary_zh, status。
    """
    stmt = select(Topic).where(Topic.status == TopicStatus.classified)
    if classification is not None:
        stmt = stmt.where(Topic.classification == TopicClassification(classification))
    stmt = stmt.order_by(Topic.consensus_score.desc())

    topics = list(session.execute(stmt).scalars().all())
    results: list[dict] = []
    for t in topics:
        summary = t.summary_zh or ""
        if len(summary) > 80:
            summary = summary[:80]
        results.append(
            {
                "topic_id": t.id,
                "classification": t.classification.value,
                "consensus_score": t.consensus_score,
                "source_count": t.source_count,
                "summary_zh": summary,
                "status": t.status.value,
            }
        )
    return results


def main() -> None:
    """CLI 入口：python -m src.pipeline classify 或 python -m src.pipeline.classifier"""
    parser = argparse.ArgumentParser(description="热/温自动分类")
    parser.add_argument("--force", action="store_true", help="强制重新分类已 classified 的话题")
    parser.add_argument(
        "--list",
        dest="list_classification",
        nargs="?",
        const="all",
        choices=LIST_CHOICES,
        help="列出已分类话题（hot/warm/不填=全部）",
    )
    args = parser.parse_args()

    if args.list_classification is not None:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)
        try:
            cls_filter = None if args.list_classification == "all" else args.list_classification
            items = list_classified_topics(session, classification=cls_filter)
            if not items:
                logger.info("无已分类话题")
                return
            for item in items:
                logger.info(
                    "topic_id={} classification={} score={:.4f} sources={} summary={}",
                    item["topic_id"],
                    item["classification"],
                    item["consensus_score"],
                    item["source_count"],
                    item["summary_zh"],
                )
        finally:
            session.close()
    else:
        result = classify_topics(force=args.force)
        logger.info(
            "分类汇总: 已分类={}, hot={}, warm={}, 跳过={}, 异常={}",
            result.classified_count,
            result.hot_count,
            result.warm_count,
            result.skipped_count,
            result.error_count,
        )


if __name__ == "__main__":
    main()
