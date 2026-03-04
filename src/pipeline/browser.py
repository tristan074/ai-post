"""候选话题列表浏览与分类覆盖模块。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.topic import Topic, TopicClassification, TopicStatus

SUMMARY_TRUNCATE_LEN = 100
VALID_CLASSIFICATIONS = ("hot", "warm")


@dataclass
class CandidateItem:
    """候选话题列表条目。"""

    rank: int
    topic_id: int
    title: str
    consensus_score: float
    source_count: int
    summary_zh: str
    classification: str
    recommended_source: str


def _pick_longest_raw_content(topic: Topic):
    """从 topic.raw_contents 中选择 content_text 最长的 RawContent。"""
    if not topic.raw_contents:
        return None
    return max(topic.raw_contents, key=lambda rc: len(rc.content_text or ""))


def browse_candidates(
    session: Session | None = None,
    classification: str | None = None,
    top_n: int | None = None,
) -> list[CandidateItem]:
    """浏览候选话题列表。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理。
        classification: 按分类过滤（hot/warm/None=全部）。
        top_n: 限制返回数量。

    Returns:
        按 consensus_score 降序排列的 CandidateItem 列表。
    """
    own_session = session is None
    if classification is not None and classification not in VALID_CLASSIFICATIONS:
        logger.warning("非法分类过滤值: {}", classification)
        return []
    if top_n is not None and top_n <= 0:
        logger.warning("top_n 必须为正整数: {}", top_n)
        return []

    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(Topic).where(Topic.status == TopicStatus.classified)
        if classification is not None:
            stmt = stmt.where(Topic.classification == TopicClassification(classification))
        stmt = stmt.order_by(Topic.consensus_score.desc())
        if top_n is not None:
            stmt = stmt.limit(top_n)

        topics = list(session.execute(stmt).scalars().all())

        items: list[CandidateItem] = []
        for rank, topic in enumerate(topics, start=1):
            longest_rc = _pick_longest_raw_content(topic)
            title = longest_rc.title if longest_rc else ""
            rec_source = ""
            if longest_rc and longest_rc.source:
                rec_source = longest_rc.source.name

            summary = topic.summary_zh or ""
            if len(summary) > SUMMARY_TRUNCATE_LEN:
                summary = summary[:SUMMARY_TRUNCATE_LEN]

            items.append(
                CandidateItem(
                    rank=rank,
                    topic_id=topic.id,
                    title=title,
                    consensus_score=topic.consensus_score,
                    source_count=topic.source_count,
                    summary_zh=summary,
                    classification=topic.classification.value,
                    recommended_source=rec_source,
                )
            )

        logger.info("浏览候选列表: 返回 {} 条（过滤={}, top_n={}）", len(items), classification, top_n)
        return items
    finally:
        if own_session:
            session.close()


def override_classification(
    session: Session | None = None,
    topic_id: int = 0,
    new_classification: str = "",
) -> bool:
    """覆盖话题分类（hot↔warm）。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理。
        topic_id: 话题 ID。
        new_classification: 新分类值（"hot" 或 "warm"）。

    Returns:
        True 成功，False 失败（topic 不存在、状态不对、值非法）。
    """
    if new_classification not in VALID_CLASSIFICATIONS:
        logger.warning("非法分类值: {}", new_classification)
        return False

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        topic = session.get(Topic, topic_id)
        if topic is None:
            logger.warning("话题不存在: topic_id={}", topic_id)
            return False

        if topic.status != TopicStatus.classified:
            logger.warning("话题状态非 classified: topic_id={}, status={}", topic_id, topic.status)
            return False

        old_classification = topic.classification.value
        topic.classification = TopicClassification(new_classification)

        session.add(
            ContentEvent(
                entity_type="topic",
                entity_id=topic.id,
                from_status="classified",
                to_status="classified",
                event_metadata={
                    "manual_override": True,
                    "old_classification": old_classification,
                    "new_classification": new_classification,
                    "consensus_score": topic.consensus_score,
                },
            )
        )

        session.flush()
        if own_session:
            session.commit()

        logger.info(
            "分类覆盖: topic_id={}, {} → {}",
            topic_id,
            old_classification,
            new_classification,
        )
        return True
    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def main() -> None:
    """CLI 入口：python -m src.pipeline browse"""

    def _positive_int(value: str) -> int:
        parsed = int(value)
        if parsed <= 0:
            raise argparse.ArgumentTypeError("top-n 必须为正整数")
        return parsed

    parser = argparse.ArgumentParser(description="候选话题列表浏览与分类覆盖")
    parser.add_argument(
        "--filter",
        dest="classification",
        choices=VALID_CLASSIFICATIONS,
        default=None,
        help="按分类过滤（hot/warm）",
    )
    parser.add_argument("--top-n", type=_positive_int, default=None, help="限制显示数量（正整数）")
    parser.add_argument(
        "--override",
        nargs=2,
        metavar=("TOPIC_ID", "CLASSIFICATION"),
        help="修改分类：--override <topic_id> <hot|warm>",
    )
    args = parser.parse_args()

    if args.override:
        topic_id_str, new_cls = args.override
        try:
            topic_id = int(topic_id_str)
        except ValueError:
            logger.error("TOPIC_ID 必须为整数: {}", topic_id_str)
            return

        if new_cls not in VALID_CLASSIFICATIONS:
            logger.error("分类值必须为 hot 或 warm: {}", new_cls)
            return

        ok = override_classification(topic_id=topic_id, new_classification=new_cls)
        if ok:
            logger.info("✅ 分类覆盖成功: topic_id={} → {}", topic_id, new_cls)
        else:
            logger.error("❌ 分类覆盖失败: topic_id={}", topic_id)
    else:
        items = browse_candidates(classification=args.classification, top_n=args.top_n)
        if not items:
            logger.info("无候选话题")
            return

        header = "{:<4} {:<40} {:<8} {:<6} {:<6} {:<15} {}"
        logger.info(header, "排名", "标题", "评分", "源数", "分类", "推荐翻译源", "摘要")
        logger.info("-" * 120)
        for item in items:
            logger.info(
                "{:<4} {:<40} {:<8.4f} {:<6} {:<6} {:<15} {}",
                item.rank,
                item.title[:38],
                item.consensus_score,
                item.source_count,
                item.classification,
                item.recommended_source[:13],
                item.summary_zh,
            )


if __name__ == "__main__":
    main()
