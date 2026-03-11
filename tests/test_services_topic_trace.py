import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.content_event import ContentEvent
from src.db.models.material import Material, MaterialPlatform, MaterialStatus
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicClassification, TopicStatus, topic_raw_content
from src.services.topic_service import get_raw_content_trace, get_topic_trace


@pytest.fixture()
def db_session() -> Session:
    """Create an in-memory SQLite session with all tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def db_with_full_trace(db_session: Session):
    """Create test data with full processing trace."""
    # 1. Create sources
    source1 = Source(name="TechCrunch", url="https://tc.com/feed", source_type=SourceType.discovery)
    source2 = Source(name="HN", url="https://hn.com", source_type=SourceType.community)
    db_session.add_all([source1, source2])
    db_session.flush()

    # 2. Create raw_contents
    rc1 = RawContent(
        source_id=source1.id,
        title="AI Breakthrough",
        url="https://tc.com/1",
        content_text="Content text 1",
        status=RawContentStatus.clustered,
    )
    rc2 = RawContent(
        source_id=source2.id,
        title="Same AI Story",
        url="https://hn.com/1",
        content_text="Content text 2",
        status=RawContentStatus.clustered,
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    # 3. Create fetch events
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc1.id,
            from_status=None,
            to_status="fetched",
        )
    )
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc2.id,
            from_status=None,
            to_status="fetched",
        )
    )

    # 4. Create cluster events
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc1.id,
            from_status="fetched",
            to_status="clustered",
            event_metadata={
                "topic_id": 1,
                "reason": "cluster_assigned",
                "cluster_batch_id": "batch-001",
            },
        )
    )
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc2.id,
            from_status="fetched",
            to_status="clustered",
            event_metadata={
                "topic_id": 1,
                "reason": "cluster_assigned",
                "cluster_batch_id": "batch-001",
            },
        )
    )
    db_session.flush()

    # 5. Create topic
    topic = Topic(
        consensus_score=8.5,
        source_count=2,
        heat_signals={"source_diversity": 0.8, "freshness": 0.6},
        classification=TopicClassification.hot,
        summary_zh="AI 重大突破",
        status=TopicStatus.classified,
    )
    db_session.add(topic)
    db_session.flush()

    # 6. Link raw_contents to topic
    db_session.execute(
        topic_raw_content.insert().values(
            [
                {"topic_id": topic.id, "raw_content_id": rc1.id},
                {"topic_id": topic.id, "raw_content_id": rc2.id},
            ]
        )
    )

    # 7. Create topic score event
    db_session.add(
        ContentEvent(
            entity_type="topic",
            entity_id=topic.id,
            from_status=None,
            to_status="scored",
            event_metadata={"consensus_score": 8.5, "reason": "consensus_scored"},
        )
    )

    # 8. Create topic classify event
    db_session.add(
        ContentEvent(
            entity_type="topic",
            entity_id=topic.id,
            from_status="scored",
            to_status="classified",
            event_metadata={"classification": "hot", "consensus_score": 8.5},
        )
    )

    db_session.commit()
    return db_session, topic, rc1, rc2


@pytest.fixture()
def db_with_dedup_trace(db_session: Session):
    """Create test data with dedup events."""
    source = Source(name="TechCrunch", url="https://tc.com/feed", source_type=SourceType.discovery)
    db_session.add(source)
    db_session.flush()

    rc1 = RawContent(
        source_id=source.id,
        title="Original Article",
        url="https://tc.com/original",
        content_text="Original content",
        status=RawContentStatus.clustered,
    )
    rc2 = RawContent(
        source_id=source.id,
        title="Duplicate Article",
        url="https://tc.com/dupe",
        content_text="Duplicate content",
        status=RawContentStatus.deduplicated,
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    # Fetch events
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc1.id,
            from_status=None,
            to_status="fetched",
        )
    )
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc2.id,
            from_status=None,
            to_status="fetched",
        )
    )

    # Dedup event for rc2
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc2.id,
            from_status="fetched",
            to_status="deduplicated",
            event_metadata={
                "reason": "url_duplicate",
                "canonical_id": rc1.id,
                "similarity_score": 0.95,
            },
        )
    )

    # Cluster event for rc1
    db_session.add(
        ContentEvent(
            entity_type="raw_content",
            entity_id=rc1.id,
            from_status="fetched",
            to_status="clustered",
            event_metadata={
                "topic_id": 1,
                "reason": "cluster_assigned",
                "cluster_batch_id": "batch-002",
            },
        )
    )
    db_session.flush()

    topic = Topic(
        consensus_score=6.0,
        source_count=1,
        heat_signals={"source_diversity": 0.5},
        classification=TopicClassification.warm,
        summary_zh="去重测试话题",
        status=TopicStatus.scored,
    )
    db_session.add(topic)
    db_session.flush()

    db_session.execute(
        topic_raw_content.insert().values(
            [
                {"topic_id": topic.id, "raw_content_id": rc1.id},
                {"topic_id": topic.id, "raw_content_id": rc2.id},
            ]
        )
    )
    db_session.commit()
    return db_session, topic, rc1, rc2


@pytest.fixture()
def db_with_material_trace(db_with_full_trace):
    """Extend full trace with material data."""
    db_session, topic, rc1, rc2 = db_with_full_trace

    material = Material(
        topic_id=topic.id,
        platform=MaterialPlatform.wechat,
        status=MaterialStatus.draft,
    )
    db_session.add(material)
    db_session.flush()

    db_session.add(
        ContentEvent(
            entity_type="material",
            entity_id=material.id,
            from_status=None,
            to_status="draft",
            event_metadata={"topic_id": topic.id, "raw_content_id": rc1.id},
        )
    )
    db_session.commit()
    return db_session, topic, rc1, rc2, material


# --- get_topic_trace tests ---


def test_get_topic_trace_returns_topic_trace(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    assert trace is not None
    assert trace.topic_id == topic.id
    assert trace.consensus_score == 8.5
    assert trace.classification == "hot"
    assert trace.status == "classified"


def test_get_topic_trace_stages_present(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    stage_names = [s.stage for s in trace.stages]
    assert "fetch" in stage_names
    assert "cluster" in stage_names
    assert "score" in stage_names
    assert "classify" in stage_names


def test_get_topic_trace_fetch_stage_summary(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    fetch_stage = next(s for s in trace.stages if s.stage == "fetch")
    assert fetch_stage.summary["source_count"] == 2
    assert len(fetch_stage.events) == 2


def test_get_topic_trace_score_stage_summary(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    score_stage = next(s for s in trace.stages if s.stage == "score")
    assert score_stage.summary["consensus_score"] == 8.5
    assert score_stage.summary["heat_signals"]["source_diversity"] == 0.8


def test_get_topic_trace_classify_stage_summary(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    classify_stage = next(s for s in trace.stages if s.stage == "classify")
    assert classify_stage.summary["classification"] == "hot"


def test_get_topic_trace_raw_contents(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    assert len(trace.raw_contents) == 2
    source_names = {rc.source_name for rc in trace.raw_contents}
    assert "TechCrunch" in source_names
    assert "HN" in source_names


def test_get_topic_trace_raw_contents_have_events(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    for rc in trace.raw_contents:
        assert len(rc.events) > 0


def test_get_topic_trace_not_found(db_session: Session) -> None:
    trace = get_topic_trace(db_session, 99999)
    assert trace is None


def test_get_topic_trace_no_events(db_session: Session) -> None:
    """Topic with no content_events returns empty stages."""
    source = Source(name="Test", url="https://test.com", source_type=SourceType.discovery)
    db_session.add(source)
    db_session.flush()

    topic = Topic(
        consensus_score=1.0,
        source_count=0,
        heat_signals={},
        classification=TopicClassification.unknown,
        status=TopicStatus.scored,
    )
    db_session.add(topic)
    db_session.commit()

    trace = get_topic_trace(db_session, topic.id)
    assert trace is not None
    assert trace.stages == []
    assert trace.raw_contents == []
    assert trace.materials == []


def test_get_topic_trace_dedup_stage(db_with_dedup_trace) -> None:
    db_session, topic, _, _ = db_with_dedup_trace
    trace = get_topic_trace(db_session, topic.id)
    dedup_stage = next((s for s in trace.stages if s.stage == "dedup"), None)
    assert dedup_stage is not None
    assert dedup_stage.summary["deduplicated_count"] == 1
    assert "url_duplicate" in dedup_stage.summary["reasons"]
    # Check event metadata
    evt = dedup_stage.events[0]
    assert evt.metadata["canonical_id"] is not None
    assert evt.metadata["similarity_score"] == 0.95


def test_get_topic_trace_cluster_stage_batch_ids(db_with_full_trace) -> None:
    db_session, topic, _, _ = db_with_full_trace
    trace = get_topic_trace(db_session, topic.id)
    cluster_stage = next(s for s in trace.stages if s.stage == "cluster")
    assert cluster_stage.summary["raw_content_count"] == 2
    assert "batch-001" in cluster_stage.summary["cluster_batch_ids"]


def test_get_topic_trace_with_materials(db_with_material_trace) -> None:
    db_session, topic, _, _, material = db_with_material_trace
    trace = get_topic_trace(db_session, topic.id)
    assert len(trace.materials) == 1
    assert trace.materials[0].id == material.id
    assert trace.materials[0].platform == "wechat"
    assert trace.materials[0].status == "draft"
    assert len(trace.materials[0].events) == 1

    # Material stage should be present
    material_stage = next((s for s in trace.stages if s.stage == "material"), None)
    assert material_stage is not None
    assert material_stage.summary["material_count"] == 1


# --- get_raw_content_trace tests ---


def test_get_raw_content_trace_found(db_with_full_trace) -> None:
    db_session, _, rc1, _ = db_with_full_trace
    trace = get_raw_content_trace(db_session, rc1.id)
    assert trace is not None
    assert trace.id == rc1.id
    assert trace.title == "AI Breakthrough"
    assert trace.source_name == "TechCrunch"
    assert trace.source_type == "discovery"
    assert len(trace.events) > 0


def test_get_raw_content_trace_with_topic(db_with_full_trace) -> None:
    db_session, topic, rc1, _ = db_with_full_trace
    trace = get_raw_content_trace(db_session, rc1.id)
    assert trace.topic_id == topic.id
    assert trace.topic_title is not None
    assert "AI" in trace.topic_title


def test_get_raw_content_trace_dedup_canonical(db_with_dedup_trace) -> None:
    db_session, _, rc1, rc2 = db_with_dedup_trace
    trace = get_raw_content_trace(db_session, rc2.id)
    assert trace.dedup_canonical_id == rc1.id
    assert trace.status == "deduplicated"


def test_get_raw_content_trace_no_topic(db_session: Session) -> None:
    """Raw content not assigned to any topic returns topic_id=None."""
    source = Source(name="Test", url="https://test.com", source_type=SourceType.discovery)
    db_session.add(source)
    db_session.flush()

    rc = RawContent(
        source_id=source.id,
        title="Standalone Article",
        url="https://test.com/standalone",
        content_text="Content",
        status=RawContentStatus.fetched,
    )
    db_session.add(rc)
    db_session.commit()

    trace = get_raw_content_trace(db_session, rc.id)
    assert trace is not None
    assert trace.topic_id is None
    assert trace.topic_title is None
    assert trace.dedup_canonical_id is None


def test_get_raw_content_trace_not_found(db_session: Session) -> None:
    trace = get_raw_content_trace(db_session, 99999)
    assert trace is None
