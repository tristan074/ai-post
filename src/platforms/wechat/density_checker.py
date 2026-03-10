"""微信公众号 AI 文本浓度检测：检测翻译成品的 AI 生成痕迹比例。"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.material import Material, MaterialStatus
from src.llm.provider import AllProvidersFailedError, Message, get_llm

DENSITY_THRESHOLD = 20


class DensityCheckError(RuntimeError):
    """AI 浓度检测失败时抛出。"""


@dataclass
class DensityCheckResult:
    """浓度检测结果。"""

    material_id: int
    ai_density_score: int
    status_changed: bool


def parse_density_score(response_text: str) -> int:
    """从 LLM 响应中提取浓度评分（0-100 整数）。"""
    text = response_text.strip().rstrip("%")
    match = re.search(r"\b(\d{1,3})\b", text)
    if not match:
        raise DensityCheckError(f"无法从 LLM 响应中提取浓度评分: {response_text!r}")
    score = int(match.group(1))
    if score < 0 or score > 100:
        raise DensityCheckError(f"浓度评分超出范围 (0-100): {score}")
    return score


def _build_density_check_messages(content: str) -> list[Message]:
    """构建浓度检测 prompt。"""
    return [
        Message(
            role="system",
            content=(
                "你是一位 AI 文本检测专家。请分析以下中文文本中 AI 生成痕迹的比例。\n\n"
                "**检测维度：**\n"
                "1. 机械化句式（过于工整的排比、对仗）\n"
                "2. 过度使用连接词（此外、另外、值得注意的是、总的来说）\n"
                "3. 缺乏口语化表达和个人风格\n"
                "4. 重复句型模式\n"
                "5. 过度使用被动语态和书面语\n\n"
                "**评分标准：**\n"
                "- 0 = 纯人工写作\n"
                "- 100 = 纯 AI 生成\n\n"
                "**输出格式：** 仅返回一个 0-100 的整数，不需要任何其他内容。"
            ),
        ),
        Message(role="user", content=content),
    ]


def check_ai_density(
    session: Session | None = None,
    material_id: int | None = None,
    topic_id: int | None = None,
) -> DensityCheckResult:
    """对 Material 的翻译成品执行 AI 浓度检测。

    Args:
        session: SQLAlchemy session，None 时自动创建并管理事务。
        material_id: Material ID。
        topic_id: Topic ID（当 material_id 为 None 时，查找最新 Material）。

    Returns:
        DensityCheckResult 包含浓度评分和状态变更信息。

    Raises:
        DensityCheckError: 检测失败时抛出。
    """
    if material_id is None and topic_id is None:
        raise DensityCheckError("需要提供 material_id 或 topic_id")

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        # Resolve material
        if material_id is not None:
            material = session.get(Material, material_id)
            if material is None:
                raise DensityCheckError(f"Material {material_id} 不存在")
        else:
            stmt = select(Material).where(Material.topic_id == topic_id).order_by(Material.id.desc()).limit(1)
            material = session.execute(stmt).scalar_one_or_none()
            if material is None:
                raise DensityCheckError(f"Topic {topic_id} 无关联的 Material")

        # Validate material state
        if material.status != MaterialStatus.draft:
            raise DensityCheckError(f"Material {material.id} 状态为 {material.status}，非 draft，无法执行浓度检测")

        if not material.content_translated:
            raise DensityCheckError(f"Material {material.id} content_translated 为空")

        # Build prompt and call LLM
        messages = _build_density_check_messages(material.content_translated)
        llm = get_llm()

        try:
            response = llm.complete(
                messages,
                call_type="density_check",
                content_ref=f"material:{material.id}",
            )
        except AllProvidersFailedError as exc:
            providers = [name for name, _ in exc.errors]
            raise DensityCheckError(f"所有 LLM 提供者失败: {providers}") from exc

        # Parse density score
        density_score = parse_density_score(response.content)

        # Persist score
        material.ai_density_score = float(density_score)
        status_changed = False

        # Apply threshold logic
        current_status = material.status.value
        if density_score >= DENSITY_THRESHOLD:
            material.status = MaterialStatus.needs_polish
            status_changed = True
            event = ContentEvent(
                entity_type="material",
                entity_id=material.id,
                from_status=current_status,
                to_status="needs_polish",
                event_metadata={
                    "action": "density_check",
                    "material_id": material.id,
                    "topic_id": material.topic_id,
                    "ai_density_score": density_score,
                    "threshold": DENSITY_THRESHOLD,
                    "call_type": "density_check",
                },
            )
        else:
            event = ContentEvent(
                entity_type="material",
                entity_id=material.id,
                from_status=None,
                to_status=current_status,
                event_metadata={
                    "action": "density_check",
                    "material_id": material.id,
                    "topic_id": material.topic_id,
                    "ai_density_score": density_score,
                    "threshold": DENSITY_THRESHOLD,
                    "call_type": "density_check",
                    "passed": True,
                },
            )

        session.add(event)
        session.flush()

        if own_session:
            session.commit()

        logger.info("Material {} 浓度检测完成，评分: {}，状态变更: {}", material.id, density_score, status_changed)

        return DensityCheckResult(
            material_id=material.id,
            ai_density_score=density_score,
            status_changed=status_changed,
        )

    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def check_ai_density_batch(
    session: Session | None = None,
) -> list[DensityCheckResult]:
    """批量检测所有 draft 且未检测过浓度的 Material。"""
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(Material).where(
            Material.status == MaterialStatus.draft,
            Material.ai_density_score.is_(None),
            Material.content_translated.isnot(None),
            Material.content_translated != "",
        )
        materials = session.execute(stmt).scalars().all()

        if not materials:
            logger.info("无待检测的 Material")
            return []

        results: list[DensityCheckResult] = []
        for material in materials:
            try:
                result = check_ai_density(session=session, material_id=material.id)
                results.append(result)
            except DensityCheckError as exc:
                logger.error("Material {} 浓度检测失败: {}", material.id, exc)

        if own_session:
            session.commit()
        return results

    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def _build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(description="微信公众号 AI 文本浓度检测")
    parser.add_argument("--material-id", type=int, default=None, help="指定 Material ID")
    parser.add_argument("--topic-id", type=int, default=None, help="指定 Topic ID（查找最新 Material）")
    return parser


def main() -> None:
    """CLI 入口：python -m src.platforms.wechat.density_checker"""
    parser = _build_parser()
    args = parser.parse_args()

    if args.material_id is not None or args.topic_id is not None:
        result = check_ai_density(
            material_id=args.material_id,
            topic_id=args.topic_id,
        )
        logger.info("浓度评分: {}, 状态变更: {}", result.ai_density_score, result.status_changed)
    else:
        # Batch mode
        results = check_ai_density_batch()
        logger.info("批量检测完成，共 {} 个 Material", len(results))
        for r in results:
            logger.info("Material {} — 评分: {}, 状态变更: {}", r.material_id, r.ai_density_score, r.status_changed)


if __name__ == "__main__":
    main()
