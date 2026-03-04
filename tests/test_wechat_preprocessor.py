"""微信翻译预处理测试：三步翻译成功流、fallback、全失败、状态校验、脏数据检测。"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, ContentEvent, LLMUsage, Material, MaterialPlatform, MaterialStatus
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicStatus, topic_raw_content
from src.llm.mock_provider import MockProvider
from src.llm.provider import LLMService, Message
from src.platforms.wechat.preprocessor import (
    TranslateBatchResult,
    TranslationPipelineError,
    translate_selected_topics,
    translate_topic_to_material,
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
    src = Source(name="TechCrunch", url="https://techcrunch.com/feed", source_type=SourceType.discovery)
    session.add(src)
    session.flush()
    return src


def _make_topic_with_content(
    session: Session,
    *,
    status: TopicStatus = TopicStatus.selected,
    author: str | None = "Alice",
    content_text: str = "This is a long English article about AI advances.",
) -> tuple[Topic, RawContent]:
    source = _make_source(session)
    topic = Topic(consensus_score=5.0, source_count=2, heat_signals={"tc": 3}, status=status)
    session.add(topic)
    session.flush()

    rc = RawContent(
        source_id=source.id,
        title="AI Breakthrough 2026",
        url="https://techcrunch.com/ai-breakthrough",
        content_text=content_text,
        author=author,
        status=RawContentStatus.clustered,
    )
    session.add(rc)
    session.flush()

    session.execute(topic_raw_content.insert().values(topic_id=topic.id, raw_content_id=rc.id))
    session.flush()

    session.refresh(topic)
    return topic, rc


def _mock_llm_service(db_session_factory, *, fail_step: int | None = None, all_fail: bool = False) -> LLMService:
    if all_fail:
        provider = MockProvider(model="mock-model", raise_exception=ConnectionError("all providers down"))
        return LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

    call_count = {"n": 0}
    original_provider = MockProvider(model="mock-model", response_content="translated content")

    class _StepAwareMock:
        name = "mock"
        model = "mock-model"

        def complete(self, messages: list[Message], **kwargs) -> ...:
            call_count["n"] += 1
            if fail_step is not None and call_count["n"] == fail_step:
                raise ConnectionError(f"step {fail_step} failed")
            return original_provider.complete(messages, **kwargs)

    return LLMService(providers=[_StepAwareMock()], session_factory=db_session_factory, pricing=PRICING)


class TestTranslateTopicSuccess:
    def test_three_step_translation_creates_material(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        assert material is not None
        assert material.platform == MaterialPlatform.wechat
        assert material.status == MaterialStatus.draft
        assert material.wave_number == 1
        assert material.content_translated is not None
        assert len(material.content_translated) > 0

    def test_attribution_present_in_translation(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session, author="Bob")
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        assert "Bob" in material.content_translated
        assert "TechCrunch" in material.content_translated
        assert "https://techcrunch.com/ai-breakthrough" in material.content_translated

    def test_attribution_with_missing_author(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session, author=None)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        assert "Unknown" in material.content_translated

    def test_three_llm_usage_records_created(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            translate_topic_to_material(session=db_session, topic_id=topic.id)

        usages = db_session.execute(select(LLMUsage).where(LLMUsage.call_type == "translate")).scalars().all()
        assert len(usages) == 3

        content_refs = sorted(u.content_ref for u in usages)
        assert f"translate:topic:{topic.id}:step:1" in content_refs
        assert f"translate:topic:{topic.id}:step:2" in content_refs
        assert f"translate:topic:{topic.id}:step:3" in content_refs

    def test_content_event_created(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        updated_topic = db_session.get(Topic, topic.id)
        assert updated_topic is not None
        assert updated_topic.status == TopicStatus.processing

        topic_events = (
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.entity_id == topic.id,
                )
            )
            .scalars()
            .all()
        )
        assert len(topic_events) == 1
        assert topic_events[0].from_status == "selected"
        assert topic_events[0].to_status == "processing"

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
        assert event.to_status == "draft"
        assert event.event_metadata["topic_id"] == topic.id
        assert event.event_metadata["raw_content_id"] == rc.id
        assert "provider_chain_used" in event.event_metadata

    def test_seo_titles_and_images_are_null(self, db_session, db_session_factory) -> None:
        topic, rc = _make_topic_with_content(db_session)
        llm_service = _mock_llm_service(db_session_factory)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        assert material.seo_titles is None
        assert material.images is None
        assert material.ai_density_score is None

    def test_selects_longest_raw_content(self, db_session, db_session_factory) -> None:
        source = _make_source(db_session)
        topic = Topic(consensus_score=3.0, source_count=2, heat_signals={}, status=TopicStatus.selected)
        db_session.add(topic)
        db_session.flush()

        short_rc = RawContent(
            source_id=source.id,
            title="Short",
            url="https://example.com/short",
            content_text="short",
            status=RawContentStatus.clustered,
        )
        long_rc = RawContent(
            source_id=source.id,
            title="Long",
            url="https://example.com/long",
            content_text="A much longer article with many words about the topic at hand.",
            author="LongAuthor",
            status=RawContentStatus.clustered,
        )
        db_session.add_all([short_rc, long_rc])
        db_session.flush()

        db_session.execute(topic_raw_content.insert().values(topic_id=topic.id, raw_content_id=short_rc.id))
        db_session.execute(topic_raw_content.insert().values(topic_id=topic.id, raw_content_id=long_rc.id))
        db_session.flush()
        db_session.refresh(topic)

        llm_service = _mock_llm_service(db_session_factory)
        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            material = translate_topic_to_material(session=db_session, topic_id=topic.id)

        assert material is not None
        assert "LongAuthor" in material.content_translated


class TestTranslateTopicRejection:
    def test_non_selected_topic_returns_none(self, db_session, db_session_factory) -> None:
        topic, _ = _make_topic_with_content(db_session, status=TopicStatus.scored)

        material = translate_topic_to_material(session=db_session, topic_id=topic.id)
        assert material is None

    def test_non_selected_topic_no_material_created(self, db_session, db_session_factory) -> None:
        topic, _ = _make_topic_with_content(db_session, status=TopicStatus.classified)

        translate_topic_to_material(session=db_session, topic_id=topic.id)

        material_count = db_session.execute(select(Material)).scalars().all()
        assert len(material_count) == 0

    def test_nonexistent_topic_returns_none(self, db_session) -> None:
        result = translate_topic_to_material(session=db_session, topic_id=99999)
        assert result is None

    def test_topic_with_no_raw_content_returns_none(self, db_session, db_session_factory) -> None:
        topic = Topic(consensus_score=1.0, source_count=0, heat_signals={}, status=TopicStatus.selected)
        db_session.add(topic)
        db_session.flush()

        result = translate_topic_to_material(session=db_session, topic_id=topic.id)
        assert result is None


class TestTranslateFailurePath:
    def test_all_providers_fail_no_dirty_data(self, db_session, db_session_factory) -> None:
        topic, _ = _make_topic_with_content(db_session)

        material_count_before = len(db_session.execute(select(Material)).scalars().all())
        event_count_before = len(db_session.execute(select(ContentEvent)).scalars().all())

        llm_service = _mock_llm_service(db_session_factory, all_fail=True)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            with pytest.raises(TranslationPipelineError, match="translation_failed"):
                translate_topic_to_material(session=db_session, topic_id=topic.id)

        material_count_after = len(db_session.execute(select(Material)).scalars().all())
        event_count_after = len(db_session.execute(select(ContentEvent)).scalars().all())

        assert material_count_after == material_count_before
        assert event_count_after == event_count_before

    def test_step2_failure_no_dirty_data(self, db_session, db_session_factory) -> None:
        topic, _ = _make_topic_with_content(db_session)

        material_count_before = len(db_session.execute(select(Material)).scalars().all())

        llm_service = _mock_llm_service(db_session_factory, fail_step=2)

        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            with pytest.raises(TranslationPipelineError, match="step=2"):
                translate_topic_to_material(session=db_session, topic_id=topic.id)

        material_count_after = len(db_session.execute(select(Material)).scalars().all())
        assert material_count_after == material_count_before


class TestBatchTranslation:
    def test_translate_selected_topics_batch(self, db_session, db_session_factory) -> None:
        topic1, _ = _make_topic_with_content(db_session)
        source2 = _make_source(db_session)
        topic2 = Topic(consensus_score=3.0, source_count=1, heat_signals={}, status=TopicStatus.selected)
        db_session.add(topic2)
        db_session.flush()
        rc2 = RawContent(
            source_id=source2.id,
            title="Article 2",
            url="https://example.com/2",
            content_text="Second article content",
            status=RawContentStatus.clustered,
        )
        db_session.add(rc2)
        db_session.flush()
        db_session.execute(topic_raw_content.insert().values(topic_id=topic2.id, raw_content_id=rc2.id))
        db_session.flush()

        llm_service = _mock_llm_service(db_session_factory)
        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            result = translate_selected_topics(session=db_session)

        assert isinstance(result, TranslateBatchResult)
        assert result.translated_count == 2
        assert result.error_count == 0

    def test_batch_with_limit(self, db_session, db_session_factory) -> None:
        _make_topic_with_content(db_session)
        source2 = _make_source(db_session)
        topic2 = Topic(consensus_score=2.0, source_count=1, heat_signals={}, status=TopicStatus.selected)
        db_session.add(topic2)
        db_session.flush()
        rc2 = RawContent(
            source_id=source2.id,
            title="Article 2",
            url="https://example.com/2b",
            content_text="Another article",
            status=RawContentStatus.clustered,
        )
        db_session.add(rc2)
        db_session.flush()
        db_session.execute(topic_raw_content.insert().values(topic_id=topic2.id, raw_content_id=rc2.id))
        db_session.flush()

        llm_service = _mock_llm_service(db_session_factory)
        with patch("src.platforms.wechat.preprocessor.get_llm", return_value=llm_service):
            result = translate_selected_topics(session=db_session, limit=1)

        assert result.translated_count == 1

    def test_no_selected_topics_returns_empty(self, db_session) -> None:
        result = translate_selected_topics(session=db_session)
        assert result.translated_count == 0
        assert result.error_count == 0
