"""AI 文本浓度检测测试：正常流程、阈值逻辑、评分解析、LLM 失败、边界情况、批量模式、CLI。"""

from __future__ import annotations

import uuid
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
from src.platforms.wechat.density_checker import (
    DENSITY_THRESHOLD,
    DensityCheckError,
    DensityCheckResult,
    check_ai_density,
    check_ai_density_batch,
    parse_density_score,
)

PRICING = {"mock-model": {"input": 1.00, "output": 2.00}}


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
    uid = uuid.uuid4().hex[:8]
    src = Source(
        name=f"TechCrunch-{uid}",
        url=f"https://techcrunch.com/feed/{uid}",
        source_type=SourceType.discovery,
    )
    session.add(src)
    session.flush()
    return src


def _make_material(
    session: Session,
    *,
    status: MaterialStatus = MaterialStatus.draft,
    content_translated: str | None = "这是一篇关于AI技术突破的翻译文章，深入分析了大模型的最新进展。",
    ai_density_score: float | None = None,
) -> Material:
    source = _make_source(session)
    topic = Topic(consensus_score=5.0, source_count=2, heat_signals={"tc": 3}, status=TopicStatus.processing)
    session.add(topic)
    session.flush()

    uid = uuid.uuid4().hex[:8]
    rc = RawContent(
        source_id=source.id,
        title=f"AI Breakthrough 2026 #{uid}",
        url=f"https://techcrunch.com/ai-breakthrough/{uid}",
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
        ai_density_score=ai_density_score,
    )
    session.add(material)
    session.flush()
    return material


def _mock_llm_service(db_session_factory, *, response_content: str = "15", fail: bool = False) -> LLMService:
    if fail:
        provider = MockProvider(model="mock-model", raise_exception=ConnectionError("all providers down"))
        return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

    provider = MockProvider(model="mock-model", response_content=response_content)
    return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)


# === Task 1 Tests: parse_density_score ===


class TestParseDensityScore:
    def test_parse_integer(self) -> None:
        assert parse_density_score("42") == 42

    def test_parse_with_whitespace(self) -> None:
        assert parse_density_score("  65  ") == 65

    def test_parse_with_percent_sign(self) -> None:
        assert parse_density_score("35%") == 35

    def test_parse_zero(self) -> None:
        assert parse_density_score("0") == 0

    def test_parse_hundred(self) -> None:
        assert parse_density_score("100") == 100

    def test_parse_embedded_in_text(self) -> None:
        assert parse_density_score("浓度评分为 72 分") == 72

    def test_parse_non_numeric_raises(self) -> None:
        with pytest.raises(DensityCheckError, match="无法从 LLM 响应中提取浓度评分"):
            parse_density_score("无法确定")

    def test_parse_empty_raises(self) -> None:
        with pytest.raises(DensityCheckError, match="无法从 LLM 响应中提取浓度评分"):
            parse_density_score("")

    def test_parse_out_of_range_raises(self) -> None:
        with pytest.raises(DensityCheckError, match="浓度评分超出范围"):
            parse_density_score("150")

    def test_parse_negative_text_extracts_digit(self) -> None:
        # "-5" contains "5" which the regex extracts as a valid score
        assert parse_density_score("-5") == 5


# === Task 1+2 Tests: check_ai_density normal flow ===


class TestCheckAiDensitySuccess:
    def test_density_below_threshold_keeps_draft(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="10")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            result = check_ai_density(session=db_session, material_id=material.id)

        assert isinstance(result, DensityCheckResult)
        assert result.ai_density_score == 10
        assert result.status_changed is False
        db_session.refresh(material)
        assert material.status == MaterialStatus.draft
        assert material.ai_density_score == 10.0

    def test_density_at_threshold_changes_to_needs_polish(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="20")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            result = check_ai_density(session=db_session, material_id=material.id)

        assert result.ai_density_score == 20
        assert result.status_changed is True
        db_session.refresh(material)
        assert material.status == MaterialStatus.needs_polish

    def test_density_above_threshold_changes_to_needs_polish(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="75")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            result = check_ai_density(session=db_session, material_id=material.id)

        assert result.ai_density_score == 75
        assert result.status_changed is True
        db_session.refresh(material)
        assert material.status == MaterialStatus.needs_polish
        assert material.ai_density_score == 75.0

    def test_density_19_keeps_draft(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="19")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            result = check_ai_density(session=db_session, material_id=material.id)

        assert result.ai_density_score == 19
        assert result.status_changed is False
        db_session.refresh(material)
        assert material.status == MaterialStatus.draft

    def test_score_stored_in_material(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="55")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            check_ai_density(session=db_session, material_id=material.id)

        db_session.refresh(material)
        assert material.ai_density_score == 55.0

    def test_llm_usage_recorded(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="30")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            check_ai_density(session=db_session, material_id=material.id)

        usages = db_session.execute(select(LLMUsage).where(LLMUsage.call_type == "density_check")).scalars().all()
        assert len(usages) == 1
        assert usages[0].content_ref == f"material:{material.id}"

    def test_content_event_recorded_below_threshold(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="10")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            check_ai_density(session=db_session, material_id=material.id)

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
        assert event.from_status is None
        assert event.to_status == "draft"  # current_status preserved
        assert event.event_metadata["action"] == "density_check"
        assert event.event_metadata["ai_density_score"] == 10
        assert event.event_metadata["passed"] is True

    def test_content_event_recorded_above_threshold(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="50")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            check_ai_density(session=db_session, material_id=material.id)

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
        assert event.from_status == "draft"
        assert event.to_status == "needs_polish"
        assert event.event_metadata["action"] == "density_check"
        assert event.event_metadata["ai_density_score"] == 50
        assert event.event_metadata["threshold"] == DENSITY_THRESHOLD
        assert "passed" not in event.event_metadata

    def test_lookup_by_topic_id(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            result = check_ai_density(session=db_session, topic_id=material.topic_id)

        assert result.material_id == material.id
        assert result.ai_density_score == 15

    def test_prompt_contains_content(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        provider = MockProvider(model="mock-model", response_content="25")
        llm_service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            check_ai_density(session=db_session, material_id=material.id)

        assert provider.last_messages is not None
        user_message = provider.last_messages[1].content
        assert material.content_translated in user_message


# === Task 4 Tests: Error handling ===


class TestCheckAiDensityErrors:
    def test_all_providers_fail_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, fail=True)

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            with pytest.raises(DensityCheckError, match="LLM 提供者失败"):
                check_ai_density(session=db_session, material_id=material.id)

    def test_material_not_found_raises(self, db_session) -> None:
        with pytest.raises(DensityCheckError, match="不存在"):
            check_ai_density(session=db_session, material_id=99999)

    def test_empty_content_raises(self, db_session) -> None:
        material = _make_material(db_session, content_translated=None)

        with pytest.raises(DensityCheckError, match="content_translated 为空"):
            check_ai_density(session=db_session, material_id=material.id)

    def test_empty_string_content_raises(self, db_session) -> None:
        material = _make_material(db_session, content_translated="")

        with pytest.raises(DensityCheckError, match="content_translated 为空"):
            check_ai_density(session=db_session, material_id=material.id)

    def test_non_draft_material_raises(self, db_session) -> None:
        material = _make_material(db_session, status=MaterialStatus.published)

        with pytest.raises(DensityCheckError, match="非 draft"):
            check_ai_density(session=db_session, material_id=material.id)

    def test_needs_polish_material_raises(self, db_session) -> None:
        material = _make_material(db_session, status=MaterialStatus.needs_polish)

        with pytest.raises(DensityCheckError, match="非 draft"):
            check_ai_density(session=db_session, material_id=material.id)

    def test_no_id_provided_raises(self, db_session) -> None:
        with pytest.raises(DensityCheckError, match="material_id 或 topic_id"):
            check_ai_density(session=db_session)

    def test_topic_with_no_material_raises(self, db_session) -> None:
        _make_source(db_session)
        topic = Topic(consensus_score=5.0, source_count=2, heat_signals={}, status=TopicStatus.processing)
        db_session.add(topic)
        db_session.flush()

        with pytest.raises(DensityCheckError, match="无关联.*Material"):
            check_ai_density(session=db_session, topic_id=topic.id)

    def test_non_numeric_llm_response_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="无法确定浓度")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            with pytest.raises(DensityCheckError, match="无法从 LLM 响应中提取浓度评分"):
                check_ai_density(session=db_session, material_id=material.id)

    def test_out_of_range_llm_response_raises(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="150")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            with pytest.raises(DensityCheckError, match="浓度评分超出范围"):
                check_ai_density(session=db_session, material_id=material.id)

    def test_llm_fail_no_dirty_data(self, db_session, db_session_factory) -> None:
        material = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, fail=True)

        score_before = material.ai_density_score
        event_count_before = len(db_session.execute(select(ContentEvent)).scalars().all())

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            with pytest.raises(DensityCheckError):
                check_ai_density(session=db_session, material_id=material.id)

        db_session.refresh(material)
        assert material.ai_density_score == score_before
        event_count_after = len(db_session.execute(select(ContentEvent)).scalars().all())
        assert event_count_after == event_count_before


# === Task 5.6 Tests: Batch mode ===


class TestCheckAiDensityBatch:
    def test_batch_processes_all_eligible(self, db_session, db_session_factory) -> None:
        m1 = _make_material(db_session)
        m2 = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 2
        material_ids = {r.material_id for r in results}
        assert m1.id in material_ids
        assert m2.id in material_ids

    def test_batch_skips_already_checked(self, db_session, db_session_factory) -> None:
        _make_material(db_session, ai_density_score=50.0)
        m2 = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 1
        assert results[0].material_id == m2.id

    def test_batch_skips_non_draft(self, db_session, db_session_factory) -> None:
        _make_material(db_session, status=MaterialStatus.published)
        m2 = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 1
        assert results[0].material_id == m2.id

    def test_batch_skips_no_content(self, db_session, db_session_factory) -> None:
        _make_material(db_session, content_translated=None)
        m2 = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 1
        assert results[0].material_id == m2.id

    def test_batch_skips_empty_string_content(self, db_session, db_session_factory) -> None:
        _make_material(db_session, content_translated="")
        m2 = _make_material(db_session)
        llm_service = _mock_llm_service(db_session_factory, response_content="15")

        with patch("src.platforms.wechat.density_checker.get_llm", return_value=llm_service):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 1
        assert results[0].material_id == m2.id

    def test_batch_empty_returns_empty(self, db_session, db_session_factory) -> None:
        results = check_ai_density_batch(session=db_session)
        assert results == []

    def test_batch_partial_failure_continues(self, db_session, db_session_factory) -> None:
        """批量模式中部分 Material 失败不阻塞其他。"""
        _make_material(db_session)
        _make_material(db_session)

        call_count = 0
        original_response = "15"

        def _get_llm_side_effect():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call fails
                provider = MockProvider(model="mock-model", raise_exception=ConnectionError("fail"))
            else:
                provider = MockProvider(model="mock-model", response_content=original_response)
            return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        with patch("src.platforms.wechat.density_checker.get_llm", side_effect=_get_llm_side_effect):
            results = check_ai_density_batch(session=db_session)

        assert len(results) == 1


# === Task 3 Tests: CLI ===


class TestDensityCheckerCLI:
    def test_cli_parser_material_id(self) -> None:
        from src.platforms.wechat.density_checker import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--material-id", "42"])
        assert args.material_id == 42

    def test_cli_parser_topic_id(self) -> None:
        from src.platforms.wechat.density_checker import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--topic-id", "10"])
        assert args.topic_id == 10

    def test_cli_parser_defaults(self) -> None:
        from src.platforms.wechat.density_checker import _build_parser

        parser = _build_parser()
        args = parser.parse_args([])
        assert args.material_id is None
        assert args.topic_id is None

    def test_cli_material_id_zero(self) -> None:
        """ID=0 不应被 falsy 检查误判。"""
        from src.platforms.wechat.density_checker import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--material-id", "0"])
        assert args.material_id is not None
        assert args.material_id == 0
