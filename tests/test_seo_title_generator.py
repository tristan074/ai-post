"""SEO 标题生成测试：正常流程、关键词验证、LLM 失败、边界情况、CLI 参数。"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, ContentEvent, LLMUsage, Material, MaterialPlatform, MaterialStatus
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicStatus, topic_raw_content
from src.llm.mock_provider import MockProvider
from src.llm.provider import LLMService
from src.platforms.wechat.seo_title_generator import (
    SEOTitleGenerationError,
    SEOTitleResult,
    generate_seo_titles,
    parse_seo_titles,
    validate_keyword_presence,
)

PRICING = {"mock-model": {"input": 1.00, "output": 2.00}}

VALID_TITLES_JSON = json.dumps(
    [
        "AI Agent 如何重塑企业效率：2026年最值得关注的技术变革",
        "ChatGPT 最新突破：大语言模型正在改变内容创作方式",
        "大模型时代到来：三大 AI 工具助力内容自动化",
    ],
    ensure_ascii=False,
)

VALID_TITLES_WITH_MARKDOWN = f"""以下是为您生成的SEO标题候选：

```json
{VALID_TITLES_JSON}
```
"""

TWO_TITLES_JSON = json.dumps(
    [
        "AI 工具革命：自动化内容创作的未来",
        "ChatGPT 引领变革：智能写作的新时代",
    ],
    ensure_ascii=False,
)

NO_KEYWORD_TITLES_JSON = json.dumps(
    [
        "技术变革来临：企业应该如何应对新挑战",
        "内容创作新趋势：深度解析自动化浪潮",
        "未来已来：技术如何改变传媒行业格局",
    ],
    ensure_ascii=False,
)


@pytest.fixture()
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def db_session_factory(db_engine):
    return sessionmaker(bind=db_engine, autocommit=False, autoflush=False, class_=Session)


@pytest.fixture()
def db_session(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


def _make_source(session: Session) -> Source:
    src = Source(name="TechCrunch", url="https://techcrunch.com/feed", source_type=SourceType.discovery)
    session.add(src)
    session.flush()
    return src


def _make_material(
    session: Session,
    *,
    status: MaterialStatus = MaterialStatus.draft,
    content_translated: str | None = "这是一篇关于AI技术突破的翻译文章，深入分析了大模型的最新进展。",
) -> Material:
    source = _make_source(session)
    topic = Topic(consensus_score=5.0, source_count=2, heat_signals={"tc": 3}, status=TopicStatus.processing)
    session.add(topic)
    session.flush()

    rc = RawContent(
        source_id=source.id,
        title="AI Breakthrough 2026",
        url="https://techcrunch.com/ai-breakthrough",
        content_text="This is an article about AI advances.",
        author="Alice",
        status=RawContentStatus.clustered,
    )
    session.add(rc)
    session.flush()
    session.execute(topic_raw_content.insert().values(topic_id=topic.id, raw_content_id=rc.id))
    session.flush()

    material = Material(
        topic_id=topic.id,
        platform=MaterialPlatform.wechat,
        content_translated=content_translated,
        status=status,
        wave_number=1,
    )
    session.add(material)
    session.flush()
    return material


def _mock_llm_service(
    db_session_factory, *, response_content: str = VALID_TITLES_JSON, fail: bool = False
) -> LLMService:
    if fail:
        provider = MockProvider(model="mock-model", raise_exception=ConnectionError("all providers down"))
        return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

    provider = MockProvider(model="mock-model", response_content=response_content)
    return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)


# === Task 1 Tests: Core module ===


class TestParseSeoTitles:
    def test_parse_valid_json_array(self) -> None:
        titles = parse_seo_titles(VALID_TITLES_JSON)
        assert len(titles) == 3
        assert "AI Agent" in titles[0]

    def test_parse_json_with_markdown_wrapper(self) -> None:
        titles = parse_seo_titles(VALID_TITLES_WITH_MARKDOWN)
        assert len(titles) == 3

    def test_parse_two_titles(self) -> None:
        titles = parse_seo_titles(TWO_TITLES_JSON)
        assert len(titles) == 2

    def test_parse_invalid_json_raises(self) -> None:
        with pytest.raises(SEOTitleGenerationError, match="解析"):
            parse_seo_titles("not json at all")

    def test_parse_empty_array_raises(self) -> None:
        with pytest.raises(SEOTitleGenerationError, match="未生成"):
            parse_seo_titles("[]")

    def test_parse_non_array_raises(self) -> None:
        with pytest.raises(SEOTitleGenerationError, match="解析"):
            parse_seo_titles('{"title": "foo"}')

    def test_parse_filters_empty_strings(self) -> None:
        data = json.dumps(["AI 工具测试标题", "", "  "])
        titles = parse_seo_titles(data)
        assert len(titles) == 1


class TestValidateKeywordPresence:
    def test_valid_title_with_ai_agent(self) -> None:
        assert validate_keyword_presence("AI Agent 如何改变世界") is True

    def test_valid_title_with_chatgpt(self) -> None:
        assert validate_keyword_presence("ChatGPT 最新进展发布") is True

    def test_valid_title_with_ai_tool_chinese(self) -> None:
        assert validate_keyword_presence("AI 工具革命来临了") is True

    def test_valid_title_with_damo(self) -> None:
        assert validate_keyword_presence("大模型时代已经到来") is True

    def test_invalid_title_no_keyword(self) -> None:
        assert validate_keyword_presence("技术变革来临了新时代") is False

    def test_keyword_after_10_chars_fails(self) -> None:
        # keyword appears after position 10
        assert validate_keyword_presence("这是一个很长的前缀然后才是AI工具") is False

    def test_case_insensitive(self) -> None:
        assert validate_keyword_presence("chatgpt 最新能力") is True
        assert validate_keyword_presence("ai agent 重大突破") is True

    def test_no_false_positive_daily(self) -> None:
        assert validate_keyword_presence("Daily报道最新技术消息") is False

    def test_no_false_positive_brain(self) -> None:
        assert validate_keyword_presence("Brain研究最新成果发布") is False

    def test_no_false_positive_email(self) -> None:
        assert validate_keyword_presence("Email营销技术趋势分析") is False

    def test_bare_ai_with_chinese_following(self) -> None:
        assert validate_keyword_presence("AI技术突破最新进展") is True

    def test_bare_ai_with_space_following(self) -> None:
        assert validate_keyword_presence("AI 最新进展发布会") is True

    def test_bare_gpt_valid(self) -> None:
        assert validate_keyword_presence("GPT 系列模型最新对比") is True


# === No-keyword warning test ===


class TestNoKeywordWarningBehavior:
    def test_titles_without_keywords_still_stored(self, db_session, db_session_factory) -> None:
        """关键词验证是 soft validation：缺失关键词时 warn 但不 reject。"""
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content=NO_KEYWORD_TITLES_JSON)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            result = generate_seo_titles(session=db_session, material_id=material.id)

        # Titles are stored even without keywords (warn-only)
        assert len(result.titles) == 3
        db_session.refresh(material)
        assert len(material.seo_titles) == 3

    def test_titles_without_keywords_logs_warning(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content=NO_KEYWORD_TITLES_JSON)

        with (
            patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service),
            patch("src.platforms.wechat.seo_title_generator.logger") as mock_logger,
        ):
            generate_seo_titles(session=db_session, material_id=material.id)

        assert mock_logger.warning.call_count == 3


# === Task 1+2 Tests: Generate and persist ===


class TestGenerateSeoTitlesSuccess:
    def test_generates_titles_and_stores(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            result = generate_seo_titles(session=db_session, material_id=material.id)

        assert isinstance(result, SEOTitleResult)
        assert len(result.titles) == 3
        assert result.material_id == material.id

        # Verify stored in DB
        db_session.refresh(material)
        assert material.seo_titles is not None
        assert len(material.seo_titles) == 3

    def test_generates_two_titles(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content=TWO_TITLES_JSON)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            result = generate_seo_titles(session=db_session, material_id=material.id, num_titles=2)

        assert len(result.titles) == 2

    def test_llm_usage_recorded(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            generate_seo_titles(session=db_session, material_id=material.id)

        usages = db_session.execute(select(LLMUsage).where(LLMUsage.call_type == "seo_title")).scalars().all()
        assert len(usages) == 1
        assert usages[0].content_ref == f"material:{material.id}"

    def test_content_event_recorded(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            generate_seo_titles(session=db_session, material_id=material.id)

        events = (
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "material",
                    ContentEvent.entity_id == material.id,
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        event = events[0]
        assert event.event_metadata["action"] == "seo_title_generation"
        assert event.event_metadata["material_id"] == material.id
        assert event.event_metadata["call_type"] == "seo_title"
        assert event.event_metadata["generated_titles_count"] == 3

    def test_custom_num_titles_in_prompt(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        provider = MockProvider(model="mock-model", response_content=TWO_TITLES_JSON)
        llm_service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            generate_seo_titles(session=db_session, material_id=material.id, num_titles=2)

        # Verify the prompt mentions the number of titles
        assert provider.last_messages is not None
        system_prompt = provider.last_messages[0].content
        assert "2" in system_prompt

    def test_handles_markdown_wrapped_response(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content=VALID_TITLES_WITH_MARKDOWN)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            result = generate_seo_titles(session=db_session, material_id=material.id)

        assert len(result.titles) == 3


# === Task 4 Tests: Error handling ===


class TestGenerateSeoTitlesErrors:
    def test_all_providers_fail_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, fail=True)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            with pytest.raises(SEOTitleGenerationError, match="LLM 提供者失败"):
                generate_seo_titles(session=db_session, material_id=material.id)

    def test_material_not_found_raises(self, db_session, db_session_factory) -> None:
        with pytest.raises(SEOTitleGenerationError, match="不存在"):
            generate_seo_titles(session=db_session, material_id=99999)

    def test_empty_content_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session, content_translated=None)

        with pytest.raises(SEOTitleGenerationError, match="content_translated 为空"):
            generate_seo_titles(session=db_session, material_id=material.id)

    def test_empty_string_content_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session, content_translated="")

        with pytest.raises(SEOTitleGenerationError, match="content_translated 为空"):
            generate_seo_titles(session=db_session, material_id=material.id)

    def test_non_draft_material_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session, status=MaterialStatus.published)

        with pytest.raises(SEOTitleGenerationError, match="非 draft"):
            generate_seo_titles(session=db_session, material_id=material.id)

    def test_llm_fail_no_dirty_data(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, fail=True)

        seo_before = material.seo_titles
        event_count_before = len(db_session.execute(select(ContentEvent)).scalars().all())

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            with pytest.raises(SEOTitleGenerationError):
                generate_seo_titles(session=db_session, material_id=material.id)

        db_session.refresh(material)
        assert material.seo_titles == seo_before
        event_count_after = len(db_session.execute(select(ContentEvent)).scalars().all())
        assert event_count_after == event_count_before


# === Task 3 Tests: CLI ===


class TestSeoTitleCLI:
    def test_cli_parser_material_id(self) -> None:
        from src.platforms.wechat.seo_title_generator import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--material-id", "42"])
        assert args.material_id == 42

    def test_cli_parser_topic_id(self) -> None:
        from src.platforms.wechat.seo_title_generator import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--topic-id", "10"])
        assert args.topic_id == 10

    def test_cli_parser_num_titles(self) -> None:
        from src.platforms.wechat.seo_title_generator import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--material-id", "1", "--num-titles", "2"])
        assert args.num_titles == 2

    def test_cli_parser_defaults(self) -> None:
        from src.platforms.wechat.seo_title_generator import _build_parser

        parser = _build_parser()
        args = parser.parse_args([])
        assert args.material_id is None
        assert args.topic_id is None
        assert args.num_titles == 3


# === Topic-based lookup test ===


class TestGenerateByTopicId:
    def test_generate_by_topic_id(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.seo_title_generator.get_llm", return_value=llm_service):
            result = generate_seo_titles(session=db_session, topic_id=material.topic_id)

        assert len(result.titles) == 3
        assert result.material_id == material.id

    def test_topic_with_no_material_raises(self, db_session, db_session_factory) -> None:
        _make_source(db_session)
        topic = Topic(consensus_score=5.0, source_count=2, heat_signals={}, status=TopicStatus.processing)
        db_session.add(topic)
        db_session.flush()

        with pytest.raises(SEOTitleGenerationError, match="无关联.*Material"):
            generate_seo_titles(session=db_session, topic_id=topic.id)

    def test_no_id_provided_raises(self, db_session) -> None:
        with pytest.raises(SEOTitleGenerationError, match="material_id 或 topic_id"):
            generate_seo_titles(session=db_session)
