"""多源共识评分模块：基于多信号加权计算 Topic 的 consensus_score。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicStatus

NEWSLETTER_NAMES = {"TLDR AI", "The Rundown AI", "Ben's Bites"}
NEWSLETTER_KEYWORDS = {"newsletter", "tldr", "rundown", "bites"}


@dataclass
class ScoreResult:
    """评分执行结果。"""

    scored_count: int = 0
    skipped_count: int = 0
    top5: list[dict] = field(default_factory=list)
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


def _compute_source_count_score(source_count: int, w_single: float, w_double: float, w_multi: float) -> float:
    if source_count >= 3:
        return w_multi
    if source_count == 2:
        return w_double
    return w_single


def _compute_hn_score(
    raw_contents: list[RawContent],
    sources_by_id: dict[int, Source],
    hn_weight: float,
    hn_max: int,
) -> tuple[float, int]:
    """返回 (hn_score, max_hn_points)。"""
    max_points = 0
    for rc in raw_contents:
        src = sources_by_id.get(rc.source_id)
        if src and src.name == "Hacker News":
            pts = 0
            if isinstance(rc.raw_metadata, dict):
                try:
                    pts = int(rc.raw_metadata.get("points", 0))
                except (ValueError, TypeError):
                    pts = 0
            max_points = max(max_points, pts)
    if max_points <= 0:
        return 0.0, 0
    normalized = min(max_points / hn_max, 1.0)
    return normalized * hn_weight, max_points


def _compute_newsletter_count(raw_contents: list[RawContent], sources_by_id: dict[int, Source]) -> int:
    count = 0
    for rc in raw_contents:
        src = sources_by_id.get(rc.source_id)
        if src and _is_newsletter_source(src):
            count += 1
    return count


def _is_newsletter_source(source: Source) -> bool:
    if source.source_type != SourceType.discovery:
        return False

    normalized = source.name.strip().lower()
    if source.name in NEWSLETTER_NAMES:
        return True
    return any(keyword in normalized for keyword in NEWSLETTER_KEYWORDS)


def _has_techmeme(raw_contents: list[RawContent], sources_by_id: dict[int, Source]) -> bool:
    for rc in raw_contents:
        src = sources_by_id.get(rc.source_id)
        if src and src.name == "Techmeme":
            return True
    return False


def _has_trigger_source(raw_contents: list[RawContent], sources_by_id: dict[int, Source]) -> bool:
    for rc in raw_contents:
        src = sources_by_id.get(rc.source_id)
        if src and src.source_type == SourceType.trigger:
            return True
    return False


def _compute_diversity(raw_contents: list[RawContent], sources_by_id: dict[int, Source]) -> int:
    types: set[str] = set()
    for rc in raw_contents:
        src = sources_by_id.get(rc.source_id)
        if src:
            types.add(src.source_type.value)
    return len(types)


def score_topics(session: Session | None = None, top_n: int = 5) -> ScoreResult:
    """评分入口函数。

    对 heat_signals 为空字典的 Topic 执行多信号加权评分，
    更新 consensus_score、heat_signals，并写入 ContentEvent。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理事务。
        top_n: 输出 Top N 候选话题数量，默认 5。
    """
    settings = get_settings()
    w_single = settings.scoring_source_weight_single
    w_double = settings.scoring_source_weight_double
    w_multi = settings.scoring_source_weight_multi
    hn_weight = settings.scoring_hn_weight
    hn_max = settings.scoring_hn_max_points
    newsletter_weight = settings.scoring_newsletter_weight
    techmeme_weight = settings.scoring_techmeme_weight
    trigger_weight = settings.scoring_trigger_weight
    diversity_weight = settings.scoring_diversity_weight

    result = ScoreResult()

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        topics = list(session.execute(select(Topic)).scalars().all())

        if not topics:
            logger.info("无待评分话题")
            return result

        source_ids: set[int] = set()
        topic_raw_map: dict[int, list[RawContent]] = {}
        for topic in topics:
            rcs = list(topic.raw_contents)
            topic_raw_map[topic.id] = rcs
            for rc in rcs:
                source_ids.add(rc.source_id)

        sources = list(session.execute(select(Source).where(Source.id.in_(source_ids))).scalars().all())
        sources_by_id: dict[int, Source] = {s.id: s for s in sources}

        topic_ids = [topic.id for topic in topics]
        existing_scored_events = {
            event.entity_id
            for event in session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.to_status == "scored",
                    ContentEvent.entity_id.in_(topic_ids),
                )
            )
            .scalars()
            .all()
        }

        scored_snapshot: list[dict] = []
        for topic in topics:
            try:
                rcs = topic_raw_map[topic.id]
                if not rcs:
                    result.skipped_count += 1
                    continue
                sc = topic.source_count

                source_count_score = _compute_source_count_score(sc, w_single, w_double, w_multi)
                techmeme = _has_techmeme(rcs, sources_by_id)
                techmeme_bonus = techmeme_weight if techmeme else 0.0
                hn_score, hn_points = _compute_hn_score(rcs, sources_by_id, hn_weight, hn_max)
                nl_count = _compute_newsletter_count(rcs, sources_by_id)
                newsletter_score = nl_count * newsletter_weight
                trigger = _has_trigger_source(rcs, sources_by_id)
                trigger_bonus = trigger_weight if trigger else 0.0
                diversity = _compute_diversity(rcs, sources_by_id)
                diversity_score = diversity * diversity_weight

                consensus = (
                    source_count_score + techmeme_bonus + hn_score + newsletter_score + trigger_bonus + diversity_score
                )

                heat = {
                    "source_count": sc,
                    "techmeme_position": techmeme,
                    "hn_points": hn_points,
                    "newsletter_count": nl_count,
                    "trigger_source": trigger,
                    "source_type_diversity": diversity,
                }

                from_status = topic.status.value

                topic.consensus_score = round(consensus, 4)
                topic.heat_signals = heat
                topic.status = TopicStatus.scored
                if topic.id not in existing_scored_events:
                    session.add(
                        ContentEvent(
                            entity_type="topic",
                            entity_id=topic.id,
                            from_status=from_status,
                            to_status="scored",
                            event_metadata={
                                "consensus_score": topic.consensus_score,
                                "reason": "consensus_scored",
                            },
                        )
                    )
                    existing_scored_events.add(topic.id)

                scored_snapshot.append(
                    {
                        "topic_id": topic.id,
                        "titles": [rc.title[:60] for rc in rcs],
                        "consensus_score": topic.consensus_score,
                        "source_count": topic.source_count,
                        "source_names": [
                            src.name for rc in rcs if (src := sources_by_id.get(rc.source_id)) is not None
                        ],
                    }
                )
                result.scored_count += 1
            except Exception as exc:  # noqa: BLE001
                error = f"topic_id={topic.id} scoring_error={exc}"
                result.errors.append(error)
                result.error_count += 1
                logger.warning("话题评分失败: {}", error)

        session.flush()
        if own_session:
            session.commit()

        scored_snapshot.sort(key=lambda item: item["consensus_score"], reverse=True)
        for rank, item in enumerate(scored_snapshot[:top_n], start=1):
            result.top5.append(
                {
                    "rank": rank,
                    "topic_id": item["topic_id"],
                    "titles": item["titles"],
                    "consensus_score": item["consensus_score"],
                    "source_count": item["source_count"],
                    "source_names": item["source_names"],
                }
            )

        logger.info(
            "评分完成: 已评分={}, 跳过={}, 异常={}, Top{}={}",
            result.scored_count,
            result.skipped_count,
            result.error_count,
            top_n,
            len(result.top5),
        )
        for item in result.top5:
            logger.info(
                "  #{} score={:.2f} sources={} titles={}",
                item["rank"],
                item["consensus_score"],
                item["source_names"],
                item["titles"],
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
    """CLI 入口：python -m src.pipeline scoring 或 python -m src.pipeline.scoring"""
    parser = argparse.ArgumentParser(description="多源共识评分")
    parser.add_argument("--top-n", type=int, default=5, help="输出 Top N 候选话题数量")
    args = parser.parse_args()

    result = score_topics(top_n=args.top_n)
    logger.info(
        "评分汇总: 已评分={}, 跳过={}, 异常={}, Top{}={}条",
        result.scored_count,
        result.skipped_count,
        result.error_count,
        args.top_n,
        len(result.top5),
    )


if __name__ == "__main__":
    main()
