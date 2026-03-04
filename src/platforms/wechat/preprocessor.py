"""微信公众号翻译预处理：将 selected Topic 的原始内容翻译润色为中文素材。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.material import Material, MaterialPlatform, MaterialStatus
from src.db.models.raw_content import RawContent
from src.db.models.topic import Topic, TopicStatus
from src.llm.provider import AllProvidersFailedError, Message, get_llm


@dataclass
class TranslateBatchResult:
    """批量翻译执行结果。"""

    translated_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


class TranslationPipelineError(RuntimeError):
    """可诊断的翻译流程错误。"""


def _select_best_raw_content(topic: Topic, raw_content_id: int | None = None) -> RawContent | None:
    """选择最佳原始内容：优先指定 ID，否则取 content_text 最长者。"""
    raw_contents: list[RawContent] = list(topic.raw_contents)
    if not raw_contents:
        return None

    if raw_content_id is not None:
        for rc in raw_contents:
            if rc.id == raw_content_id:
                return rc
        return None

    return max(raw_contents, key=lambda rc: len(rc.content_text or ""))


def _build_step1_messages(content: str) -> list[Message]:
    """第一步：直译。"""
    return [
        Message(
            role="system",
            content=(
                "你是一位精通英文和中文的翻译专家。请将以下英文内容直译为中文，"
                "保留原文的所有细节和信息，翻译要准确、完整。"
            ),
        ),
        Message(role="user", content=content),
    ]


def _build_step2_messages(literal_translation: str) -> list[Message]:
    """第二步：意译润色。"""
    return [
        Message(
            role="system",
            content=(
                "你是一位资深中文科技编辑。请对以下直译文本进行意译润色，"
                "使其更加通顺自然，消除翻译腔，同时保持信息完整和准确。"
                "保留所有专业术语的准确翻译。"
            ),
        ),
        Message(role="user", content=literal_translation),
    ]


def _build_step3_messages(polished_translation: str) -> list[Message]:
    """第三步：中文风格优化（公众号风格）。"""
    return [
        Message(
            role="system",
            content=(
                "你是一位微信公众号内容编辑。请对以下中文译文进行风格优化，使其适合公众号发布：\n"
                "1. 语言流畅、段落分明\n"
                "2. 适当使用小标题分段（如有必要）\n"
                "3. 保持专业性的同时增加可读性\n"
                "4. 不要添加原文没有的信息\n"
                "5. 直接输出优化后的正文，不要加说明"
            ),
        ),
        Message(role="user", content=polished_translation),
    ]


def _build_attribution(raw_content: RawContent) -> str:
    """构建来源标注文本。"""
    author = raw_content.author or "Unknown"
    source_name = raw_content.source.name if raw_content.source else "Unknown"
    url = raw_content.url or ""
    return f"\n\n---\n来源：{author} / {source_name}\n原文链接：{url}"


def _run_translate_step(
    *,
    llm,
    step_no: int,
    messages: list[Message],
    topic_id: int,
    raw_content_id: int,
    content_ref_prefix: str,
) -> str:
    try:
        response = llm.complete(
            messages,
            call_type="translate",
            content_ref=f"{content_ref_prefix}:step:{step_no}",
        )
        return response.content
    except AllProvidersFailedError as exc:
        providers = [provider_name for provider_name, _ in exc.errors]
        details = (
            f"translation_failed topic_id={topic_id} raw_content_id={raw_content_id} "
            f"step={step_no} providers={providers}"
        )
        raise TranslationPipelineError(details) from exc


def translate_topic_to_material(
    session: Session | None = None,
    topic_id: int = 0,
    raw_content_id: int | None = None,
) -> Material | None:
    """将单个 selected Topic 翻译为 Material（三步翻译）。

    Args:
        session: SQLAlchemy session，None 时自动创建并管理事务。
        topic_id: 待翻译的 Topic ID。
        raw_content_id: 指定原始内容 ID，None 时自动选择最长者。

    Returns:
        创建的 Material 对象，失败时返回 None。
    """
    if topic_id <= 0:
        logger.warning("topic_id 非法: {}", topic_id)
        return None

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        topic = session.get(Topic, topic_id)
        if topic is None:
            logger.warning("Topic {} 不存在", topic_id)
            return None

        if topic.status != TopicStatus.selected:
            logger.warning("Topic {} 状态为 {}，非 selected，跳过", topic_id, topic.status)
            return None

        raw_content = _select_best_raw_content(topic, raw_content_id)
        if raw_content is None:
            logger.warning("Topic {} 无可用 RawContent", topic_id)
            return None

        # 可选状态语义：进入翻译处理时把 Topic 标记为 processing，并记录事件。
        topic.status = TopicStatus.processing
        topic_processing_event = ContentEvent(
            entity_type="topic",
            entity_id=topic.id,
            from_status=TopicStatus.selected.value,
            to_status=TopicStatus.processing.value,
            event_metadata={"reason": "wechat_translation_started"},
        )
        session.add(topic_processing_event)
        session.flush()

        llm = get_llm()
        content_ref_prefix = f"translate:topic:{topic_id}"
        literal_translation = _run_translate_step(
            llm=llm,
            step_no=1,
            messages=_build_step1_messages(raw_content.content_text),
            topic_id=topic_id,
            raw_content_id=raw_content.id,
            content_ref_prefix=content_ref_prefix,
        )
        polished_translation = _run_translate_step(
            llm=llm,
            step_no=2,
            messages=_build_step2_messages(literal_translation),
            topic_id=topic_id,
            raw_content_id=raw_content.id,
            content_ref_prefix=content_ref_prefix,
        )
        final_translation = _run_translate_step(
            llm=llm,
            step_no=3,
            messages=_build_step3_messages(polished_translation),
            topic_id=topic_id,
            raw_content_id=raw_content.id,
            content_ref_prefix=content_ref_prefix,
        )

        attribution = _build_attribution(raw_content)
        content_with_attribution = final_translation + attribution

        material = Material(
            topic_id=topic.id,
            platform=MaterialPlatform.wechat,
            content_translated=content_with_attribution,
            status=MaterialStatus.draft,
            wave_number=1,
        )
        session.add(material)
        session.flush()

        event = ContentEvent(
            entity_type="material",
            entity_id=material.id,
            from_status=None,
            to_status="draft",
            event_metadata={
                "topic_id": topic.id,
                "raw_content_id": raw_content.id,
                "provider_chain_used": "managed_by_llm_service_fallback",
            },
        )
        session.add(event)
        session.flush()

        if own_session:
            session.commit()

        logger.info("Topic {} -> Material {} 翻译完成", topic_id, material.id)
        return material
    except Exception:
        session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def translate_selected_topics(
    session: Session | None = None,
    limit: int | None = None,
) -> TranslateBatchResult:
    """批量翻译所有 selected 状态的 Topic。

    Args:
        session: SQLAlchemy session，None 时自动创建并管理事务。
        limit: 最多翻译数量，None 表示全部。

    Returns:
        TranslateBatchResult 批量翻译结果。
    """
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    result = TranslateBatchResult()

    try:
        stmt = select(Topic).where(Topic.status == TopicStatus.selected)
        topics = list(session.execute(stmt).scalars().all())

        if limit is not None:
            topics = topics[:limit]

        if not topics:
            logger.info("无待翻译的 selected Topic")
            return result

        for topic in topics:
            try:
                material = translate_topic_to_material(session=session, topic_id=topic.id)
                if material is not None:
                    result.translated_count += 1
                    if not own_session:
                        session.commit()
                else:
                    result.skipped_count += 1
            except Exception as exc:  # noqa: BLE001
                error = f"topic_id={topic.id} translate_error={exc}"
                result.errors.append(error)
                result.error_count += 1
                logger.warning("Topic {} 翻译失败: {}", topic.id, exc)

        session.flush()
        if own_session:
            session.commit()

        logger.info(
            "批量翻译完成: 已翻译={}, 跳过={}, 异常={}",
            result.translated_count,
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
    """CLI 入口：python -m src.platforms.wechat.preprocessor"""
    parser = argparse.ArgumentParser(description="微信公众号翻译预处理")
    parser.add_argument("--topic-id", type=int, default=None, help="指定翻译的 Topic ID")
    parser.add_argument("--raw-content-id", type=int, default=None, help="指定原始内容 ID")
    parser.add_argument("--limit", type=int, default=None, help="批量翻译最大数量")
    args = parser.parse_args()

    if args.topic_id is not None:
        material = translate_topic_to_material(topic_id=args.topic_id, raw_content_id=args.raw_content_id)
        if material:
            logger.info("翻译完成: Material ID={}", material.id)
        else:
            logger.warning("翻译失败或跳过")
    else:
        result = translate_selected_topics(limit=args.limit)
        logger.info(
            "批量翻译汇总: 已翻译={}, 跳过={}, 异常={}",
            result.translated_count,
            result.skipped_count,
            result.error_count,
        )


if __name__ == "__main__":
    main()
