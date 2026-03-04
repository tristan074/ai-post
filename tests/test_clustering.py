"""Tests for topic clustering pipeline (Story 2.1)."""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, ContentEvent, LLMUsage, RawContent, RawContentStatus, Source, SourceType, Topic
from src.llm.mock_provider import MockProvider
from src.llm.provider import LLMService
from src.pipeline.clustering import ClusterResult, cluster_raw_contents


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    session = factory()
    yield session
    session.close()


def _make_source(session: Session, name: str) -> Source:
    source = Source(
        name=name,
        url=f"https://{name.lower().replace(' ', '-')}.example.com/feed",
        source_type=SourceType.content,
        refresh_interval=3600,
        priority=1,
        enabled=True,
    )
    session.add(source)
    session.flush()
    return source


def _make_raw_content(
    session: Session,
    source: Source,
    title: str,
    url: str,
    status: RawContentStatus = RawContentStatus.fetched,
    fetched_at: datetime | None = None,
) -> RawContent:
    row = RawContent(
        source_id=source.id,
        title=title,
        url=url,
        content_text=f"{title} full content",
        raw_metadata={},
        status=status,
        fetched_at=fetched_at or datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row


def _patch_cluster_runtime(mock_settings, mock_get_llm, session: Session, llm_json: str) -> None:
    mock_settings.return_value.cluster_batch_size = 20
    mock_settings.return_value.cluster_min_confidence = 0.7

    service = LLMService(
        providers=[MockProvider(response_content=llm_json)],
        session_factory=sessionmaker(bind=session.bind, autocommit=False, autoflush=False, class_=Session),
        pricing={"mock-model": {"input": 1.0, "output": 1.0}},
    )
    mock_get_llm.return_value = service


class TestClusteringPipeline:
    @patch("src.pipeline.clustering.get_llm")
    @patch("src.pipeline.clustering.get_settings")
    def test_creates_topic_relationship_status_and_events(self, mock_settings, mock_get_llm, db_session: Session) -> None:
        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        c1 = _make_raw_content(db_session, s1, "OpenAI launches model", "https://a.example.com/1")
        c2 = _make_raw_content(db_session, s2, "OpenAI launches new model", "https://b.example.com/2")
        db_session.commit()

        _patch_cluster_runtime(
            mock_settings,
            mock_get_llm,
            db_session,
            '{"clusters":[{"content_ids":[%d,%d],"confidence":0.91,"reason":"same_event"}]}' % (c1.id, c2.id),
        )
        result = cluster_raw_contents(session=db_session)

        topics = db_session.execute(select(Topic)).scalars().all()
        events = (
            db_session.execute(select(ContentEvent).where(ContentEvent.to_status == "clustered")).scalars().all()
        )
        relation_rows = db_session.execute(select(Topic.id, RawContent.id).join(Topic.raw_contents)).all()

        assert result.topic_count == 1
        assert result.updated_count == 2
        assert result.event_count == 2
        assert len(topics) == 1
        assert topics[0].source_count == 2
        assert len(relation_rows) == 2
        assert len(events) == 2
        assert {e.event_metadata["reason"] for e in events} == {"cluster_assigned"}

        db_session.refresh(c1)
        db_session.refresh(c2)
        assert c1.status == RawContentStatus.clustered
        assert c2.status == RawContentStatus.clustered

    @patch("src.pipeline.clustering.get_llm")
    @patch("src.pipeline.clustering.get_settings")
    def test_records_llm_usage_with_call_type_cluster(self, mock_settings, mock_get_llm, db_session: Session) -> None:
        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        c1 = _make_raw_content(db_session, s1, "Nvidia keynote", "https://a.example.com/keynote")
        c2 = _make_raw_content(db_session, s2, "NVIDIA keynote highlights", "https://b.example.com/keynote")
        db_session.commit()

        _patch_cluster_runtime(
            mock_settings,
            mock_get_llm,
            db_session,
            '{"clusters":[{"content_ids":[%d,%d],"confidence":0.88,"reason":"same_event"}]}' % (c1.id, c2.id),
        )
        cluster_raw_contents(session=db_session)

        usages = db_session.execute(select(LLMUsage)).scalars().all()
        assert len(usages) == 1
        assert usages[0].call_type == "cluster"
        assert usages[0].content_ref is not None
        assert usages[0].content_ref.startswith("cluster-batch:")

    @patch("src.pipeline.clustering.get_llm")
    @patch("src.pipeline.clustering.get_settings")
    def test_three_sources_clustered_into_one_topic_with_source_count_3(
        self, mock_settings, mock_get_llm, db_session: Session
    ) -> None:
        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        s3 = _make_source(db_session, "Source C")
        c1 = _make_raw_content(db_session, s1, "Anthropic releases model", "https://a.example.com/a")
        c2 = _make_raw_content(db_session, s2, "Anthropic model release", "https://b.example.com/b")
        c3 = _make_raw_content(db_session, s3, "Breaking Anthropic model launch", "https://c.example.com/c")
        db_session.commit()

        _patch_cluster_runtime(
            mock_settings,
            mock_get_llm,
            db_session,
            '{"clusters":[{"content_ids":[%d,%d,%d],"confidence":0.9,"reason":"same_event"}]}'
            % (c1.id, c2.id, c3.id),
        )
        result = cluster_raw_contents(session=db_session)

        topic = db_session.execute(select(Topic)).scalar_one()
        assert result.topic_count == 1
        assert topic.source_count == 3

    @patch("src.pipeline.clustering.get_llm")
    @patch("src.pipeline.clustering.get_settings")
    def test_idempotent_second_run_has_no_new_updates(self, mock_settings, mock_get_llm, db_session: Session) -> None:
        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        c1 = _make_raw_content(db_session, s1, "Meta updates model", "https://a.example.com/meta")
        c2 = _make_raw_content(db_session, s2, "Meta model update", "https://b.example.com/meta")
        db_session.commit()

        _patch_cluster_runtime(
            mock_settings,
            mock_get_llm,
            db_session,
            '{"clusters":[{"content_ids":[%d,%d],"confidence":0.89,"reason":"same_event"}]}' % (c1.id, c2.id),
        )
        first = cluster_raw_contents(session=db_session)
        second = cluster_raw_contents(session=db_session)

        relation_count = len(db_session.execute(select(Topic.id, RawContent.id).join(Topic.raw_contents)).all())

        assert first.updated_count == 2
        assert second.updated_count == 0
        assert second.topic_count == 0
        assert relation_count == 2

    @patch("src.pipeline.clustering.get_llm")
    @patch("src.pipeline.clustering.get_settings")
    def test_invalid_llm_output_is_counted_as_error(self, mock_settings, mock_get_llm, db_session: Session) -> None:
        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        _make_raw_content(db_session, s1, "x", "https://a.example.com/x")
        _make_raw_content(db_session, s2, "y", "https://b.example.com/y")
        db_session.commit()

        _patch_cluster_runtime(mock_settings, mock_get_llm, db_session, "not-json")
        result = cluster_raw_contents(session=db_session)

        assert result.error_count == 1
        assert result.topic_count == 0


class TestClusterResult:
    def test_default_values(self) -> None:
        result = ClusterResult()
        assert result.candidate_count == 0
        assert result.topic_count == 0
        assert result.updated_count == 0
        assert result.event_count == 0
        assert result.error_count == 0
        assert result.errors == []


class TestCLI:
    @patch("src.pipeline.clustering.cluster_raw_contents")
    @patch("src.pipeline.clustering.logger")
    def test_main_calls_cluster_and_logs(self, mock_logger, mock_cluster, monkeypatch) -> None:
        from src.pipeline.clustering import main

        mock_cluster.return_value = ClusterResult(
            candidate_count=10,
            topic_count=3,
            updated_count=8,
            event_count=8,
            error_count=0,
        )
        monkeypatch.setattr("sys.argv", ["clustering"])

        main()

        mock_cluster.assert_called_once_with(min_cluster_size=2, source_ids=None)
        assert mock_logger.info.call_count >= 1

    @patch("src.pipeline.clustering.cluster_raw_contents")
    @patch("src.pipeline.clustering.logger")
    def test_main_with_args(self, mock_logger, mock_cluster, monkeypatch) -> None:
        from src.pipeline.clustering import main

        mock_cluster.return_value = ClusterResult()
        monkeypatch.setattr("sys.argv", ["clustering", "--min-cluster-size", "3", "--source-ids", "1", "2"])

        main()

        mock_cluster.assert_called_once_with(min_cluster_size=3, source_ids=[1, 2])


def test_topic_and_bridge_table_exist_in_metadata() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    assert "topics" in table_names
    assert "topic_raw_content" in table_names
