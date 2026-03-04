"""中文摘要生成模块：为 scored 状态的 Topic 生成约 200 字中文摘要。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.db.models.topic import Topic, TopicStatus
from src.llm.provider import Message, get_llm

MIN_SUMMARY_LENGTH = 150
MAX_SUMMARY_LENGTH = 300


@dataclass
class SummarizeResult:
    """摘要生成执行结果。"""

    summarized_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


def _build_messages(topic: Topic, max_chars: int, target_length: int) -> list[Message]:
    system_content = (
        f"你是一位 AI 行业资深中文编辑。你的任务是将多条英文科技新闻原文归纳为一段约 {target_length} 字的中文摘要。\n"
        "\n"
        "要求：\n"
        "1. 覆盖话题核心内容（发生了什么、有什么新功能/变化）\n"
        "2. 明确提及涉及的公司、产品或技术名称\n"
        "3. 简要分析对行业或用户的影响\n"
        "4. 语言风格：专业但易读，避免翻译腔\n"
        "5. 直接输出摘要文本，不要加标题、编号或其他格式"
    )

    raw_contents = list(topic.raw_contents)
    parts: list[str] = []
    for idx, rc in enumerate(raw_contents, start=1):
        content_text = (rc.content_text or "")[:max_chars]
        parts.append(f"--- 报道 {idx} ---\n标题：{rc.title}\n内容：{content_text}")

    user_content = (
        f"以下是关于同一话题的 {len(raw_contents)} 条原始报道：\n\n"
        + "\n\n".join(parts)
        + f"\n\n请生成约 {target_length} 字的中文摘要。"
    )

    return [
        Message(role="system", content=system_content),
        Message(role="user", content=user_content),
    ]


def _normalize_summary(raw_summary: str) -> str:
    summary = raw_summary.strip()
    if len(summary) > MAX_SUMMARY_LENGTH:
        return summary[:MAX_SUMMARY_LENGTH].strip()
    if len(summary) < MIN_SUMMARY_LENGTH:
        raise ValueError(f"summary_too_short len={len(summary)} min_required={MIN_SUMMARY_LENGTH}")
    return summary


def summarize_topics(
    session: Session | None = None,
    force: bool = False,
    top_n: int | None = None,
) -> SummarizeResult:
    """摘要生成入口函数。

    Args:
        session: SQLAlchemy session。None 时自动创建并管理事务。
        force: True 时重新生成已有 summary_zh 的 Topic。
        top_n: 仅为 consensus_score 排名前 N 的话题生成摘要（None=全部）。
    """
    settings = get_settings()
    max_chars = settings.summarize_max_content_chars
    target_length = settings.summarize_target_length
    result = SummarizeResult()

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(Topic).where(Topic.status == TopicStatus.scored).order_by(Topic.consensus_score.desc())
        all_scored_topics = list(session.execute(stmt).scalars().all())
        topics: list[Topic] = []
        for topic in all_scored_topics:
            if not force and topic.summary_zh is not None:
                result.skipped_count += 1
                continue
            topics.append(topic)

        if top_n is not None:
            topics = topics[:top_n]

        if not topics:
            logger.info("无待摘要话题")
            return result

        llm = get_llm()

        for topic in topics:
            try:
                messages = _build_messages(topic, max_chars, target_length)
                content_ref = f"summarize:topic:{topic.id}"
                response = llm.complete(messages, call_type="summarize", content_ref=content_ref)
                topic.summary_zh = _normalize_summary(response.content)
                result.summarized_count += 1
                logger.debug("topic_id={} 摘要生成成功, len={}", topic.id, len(topic.summary_zh))
            except Exception as exc:  # noqa: BLE001
                error = f"topic_id={topic.id} summarize_error={exc}"
                result.errors.append(error)
                result.error_count += 1
                logger.warning("话题摘要生成失败: {}", error)

        session.flush()
        if own_session:
            session.commit()

        logger.info(
            "摘要生成完成: 已生成={}, 跳过={}, 异常={}",
            result.summarized_count,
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


def main() -> None:
    """CLI 入口：python -m src.pipeline summarize 或 python -m src.pipeline.summarizer"""
    parser = argparse.ArgumentParser(description="中文摘要生成")
    parser.add_argument("--force", action="store_true", help="强制重新生成已有摘要的话题")
    parser.add_argument("--top-n", type=int, default=None, help="仅处理评分最高的 N 个话题")
    args = parser.parse_args()

    result = summarize_topics(force=args.force, top_n=args.top_n)
    logger.info(
        "摘要汇总: 已生成={}, 跳过={}, 异常={}",
        result.summarized_count,
        result.skipped_count,
        result.error_count,
    )


if __name__ == "__main__":
    main()
