"""微信公众号 SEO 标题生成：为翻译成品生成 2-3 个 SEO 优化标题候选。"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.material import Material, MaterialStatus
from src.llm.provider import AllProvidersFailedError, Message, get_llm

SEO_KEYWORDS = [
    "ai agent",
    "ai 工具",
    "ai工具",
    "chatgpt",
    "大模型",
    "大语言模型",
    "claude",
    "gemini",
    "copilot",
    "openai",
    "人工智能",
]

# Short keywords prone to false positives (e.g. "ai" in "daily", "gpt" in substring)
# Use word boundary regex matching for these
_BOUNDARY_KEYWORDS = ["ai", "gpt"]


class SEOTitleGenerationError(RuntimeError):
    """SEO 标题生成失败时抛出。"""


@dataclass
class SEOTitleResult:
    """SEO 标题生成结果。"""

    material_id: int
    titles: list[str] = field(default_factory=list)


def validate_keyword_presence(title: str) -> bool:
    """验证标题前 10 个字符是否包含核心关键词。"""
    prefix = title[:10].lower()
    # Substring match for longer keywords (no false positive risk)
    if any(kw in prefix for kw in SEO_KEYWORDS):
        return True
    # ASCII-letter boundary match for short keywords to avoid "ai" in "daily" etc.
    # Matches "ai" not surrounded by ASCII letters (Chinese chars, spaces, punctuation are OK)
    return any(re.search(rf"(?<![a-z]){kw}(?![a-z])", prefix) for kw in _BOUNDARY_KEYWORDS)


def parse_seo_titles(raw_response: str) -> list[str]:
    """从 LLM 返回中解析标题列表。

    支持纯 JSON 数组和 markdown 代码块包裹的 JSON。

    Args:
        raw_response: LLM 返回的原始文本。

    Returns:
        解析后的标题列表。

    Raises:
        SEOTitleGenerationError: 解析失败或结果为空。
    """
    text = raw_response.strip()

    # Extract JSON from markdown code block if present
    code_block_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if code_block_match:
        text = code_block_match.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SEOTitleGenerationError(f"SEO 标题解析失败：无法解析 JSON: {exc}") from exc

    if not isinstance(parsed, list):
        raise SEOTitleGenerationError("SEO 标题解析失败：返回格式非数组")

    titles = [t.strip() for t in parsed if isinstance(t, str) and t.strip()]

    if not titles:
        raise SEOTitleGenerationError("SEO 标题未生成：解析后列表为空")

    return titles


def _build_seo_title_messages(content: str, num_titles: int) -> list[Message]:
    """构建 SEO 标题生成的 prompt。"""
    keywords_str = "、".join(["AI 工具", "大模型", "ChatGPT", "AI Agent", "人工智能", "GPT", "Claude"])
    return [
        Message(
            role="system",
            content=(
                f"你是一位微信公众号 SEO 优化专家。请根据以下文章内容生成 {num_titles} 个 SEO 优化标题候选。\n\n"
                "**严格要求：**\n"
                f"1. 每个标题的前 10 个字必须包含以下核心关键词之一：{keywords_str}\n"
                "2. 标题长度控制在 20-40 字之间\n"
                "3. 标题要吸引点击，同时保持专业性\n"
                "4. 适合微信搜一搜的 SEO 排名优化\n\n"
                "**输出格式：** 仅输出 JSON 数组，不要添加任何说明文字。\n"
                '示例：["AI Agent 如何重塑企业效率", "ChatGPT 最新突破解析"]'
            ),
        ),
        Message(role="user", content=content),
    ]


def generate_seo_titles(
    session: Session | None = None,
    material_id: int | None = None,
    topic_id: int | None = None,
    num_titles: int = 3,
) -> SEOTitleResult:
    """为 Material 生成 SEO 优化标题候选。

    Args:
        session: SQLAlchemy session，None 时自动创建并管理事务。
        material_id: Material ID。
        topic_id: Topic ID（当 material_id 为 None 时，查找最新 Material）。
        num_titles: 生成的标题数量（默认 3）。

    Returns:
        SEOTitleResult 包含生成的标题。

    Raises:
        SEOTitleGenerationError: 生成失败时抛出。
    """
    if material_id is None and topic_id is None:
        raise SEOTitleGenerationError("需要提供 material_id 或 topic_id")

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
                raise SEOTitleGenerationError(f"Material {material_id} 不存在")
        else:
            stmt = select(Material).where(Material.topic_id == topic_id).order_by(Material.id.desc()).limit(1)
            material = session.execute(stmt).scalar_one_or_none()
            if material is None:
                raise SEOTitleGenerationError(f"Topic {topic_id} 无关联的 Material")

        # Validate material state
        if material.status != MaterialStatus.draft:
            raise SEOTitleGenerationError(
                f"Material {material.id} 状态为 {material.status}，非 draft，无法生成 SEO 标题"
            )

        if not material.content_translated:
            raise SEOTitleGenerationError(f"Material {material.id} content_translated 为空")

        # Build prompt and call LLM
        messages = _build_seo_title_messages(material.content_translated, num_titles)
        llm = get_llm()

        try:
            response = llm.complete(
                messages,
                call_type="seo_title",
                content_ref=f"material:{material.id}",
            )
        except AllProvidersFailedError as exc:
            providers = [name for name, _ in exc.errors]
            raise SEOTitleGenerationError(f"所有 LLM 提供者失败: {providers}") from exc

        # Parse titles
        titles = parse_seo_titles(response.content)

        # Validate keyword presence (log warnings but don't reject)
        for title in titles:
            if not validate_keyword_presence(title):
                logger.warning("SEO 标题关键词验证失败（前10字无核心关键词）: {}", title)

        # Persist to Material.seo_titles
        material.seo_titles = titles
        session.flush()

        # Record ContentEvent
        event = ContentEvent(
            entity_type="material",
            entity_id=material.id,
            from_status=None,
            to_status="draft",
            event_metadata={
                "action": "seo_title_generation",
                "material_id": material.id,
                "topic_id": material.topic_id,
                "generated_titles_count": len(titles),
                "call_type": "seo_title",
            },
        )
        session.add(event)
        session.flush()

        if own_session:
            session.commit()

        logger.info("Material {} SEO 标题生成完成，共 {} 个候选", material.id, len(titles))

        return SEOTitleResult(material_id=material.id, titles=titles)

    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def _build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(description="微信公众号 SEO 标题生成")
    parser.add_argument("--material-id", type=int, default=None, help="指定 Material ID")
    parser.add_argument("--topic-id", type=int, default=None, help="指定 Topic ID（查找最新 Material）")
    parser.add_argument("--num-titles", type=int, default=3, help="生成标题数量（默认 3）")
    return parser


def main() -> None:
    """CLI 入口：python -m src.platforms.wechat.seo_title_generator"""
    parser = _build_parser()
    args = parser.parse_args()

    if args.material_id is not None or args.topic_id is not None:
        result = generate_seo_titles(
            material_id=args.material_id,
            topic_id=args.topic_id,
            num_titles=args.num_titles,
        )
        for i, title in enumerate(result.titles, 1):
            logger.info("候选标题 {}: {}", i, title)
        logger.info("共生成 {} 个 SEO 标题", len(result.titles))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
