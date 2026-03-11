from datetime import UTC, datetime

from src.schemas.topic import (
    RawContentTrace,
    TopicTrace,
    TraceEvent,
    TraceMaterialItem,
    TraceRawContentItem,
    TraceStage,
)

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)


def _make_event(**overrides: object) -> dict:
    defaults = {
        "id": 1,
        "entity_type": "raw_content",
        "entity_id": 10,
        "from_status": None,
        "to_status": "fetched",
        "timestamp": NOW,
        "metadata": {},
    }
    defaults.update(overrides)
    return defaults


def test_trace_event_serialization() -> None:
    evt = TraceEvent(**_make_event())
    assert evt.id == 1
    assert evt.entity_type == "raw_content"
    assert evt.from_status is None
    assert evt.to_status == "fetched"
    assert evt.metadata == {}


def test_trace_event_with_metadata() -> None:
    evt = TraceEvent(**_make_event(metadata={"reason": "url_duplicate", "canonical_id": 5}))
    assert evt.metadata["reason"] == "url_duplicate"
    assert evt.metadata["canonical_id"] == 5


def test_trace_stage_summary_is_dict() -> None:
    stage = TraceStage(
        stage="fetch",
        timestamp=NOW,
        summary={"source_count": 2},
        events=[],
    )
    assert isinstance(stage.summary, dict)
    assert stage.summary["source_count"] == 2


def test_trace_stage_timestamp_nullable() -> None:
    stage = TraceStage(stage="fetch", timestamp=None, summary={}, events=[])
    assert stage.timestamp is None


def test_trace_raw_content_item() -> None:
    item = TraceRawContentItem(
        id=1,
        source_name="TechCrunch",
        source_type="discovery",
        title="AI Breakthrough",
        url="https://tc.com/1",
        fetched_at=NOW,
        status="clustered",
        events=[TraceEvent(**_make_event())],
    )
    assert item.source_name == "TechCrunch"
    assert len(item.events) == 1


def test_trace_material_item() -> None:
    item = TraceMaterialItem(
        id=1,
        platform="wechat",
        status="draft",
        created_at=NOW,
        events=[],
    )
    assert item.platform == "wechat"
    assert item.events == []


def test_topic_trace_full_structure() -> None:
    trace = TopicTrace(
        topic_id=1,
        consensus_score=8.5,
        classification="hot",
        status="classified",
        created_at=NOW,
        raw_contents=[],
        stages=[
            TraceStage(stage="fetch", timestamp=NOW, summary={}, events=[]),
            TraceStage(stage="score", timestamp=NOW, summary={}, events=[]),
        ],
        materials=[],
    )
    assert trace.topic_id == 1
    assert len(trace.stages) == 2
    assert trace.stages[0].stage == "fetch"


def test_raw_content_trace_fields() -> None:
    trace = RawContentTrace(
        id=1,
        title="AI Breakthrough",
        url="https://tc.com/1",
        status="clustered",
        source_name="TechCrunch",
        source_type="discovery",
        fetched_at=NOW,
        events=[],
        topic_id=5,
        topic_title="AI Topic",
        dedup_canonical_id=None,
    )
    assert trace.topic_id == 5
    assert trace.dedup_canonical_id is None


def test_raw_content_trace_all_nullable_fields_none() -> None:
    trace = RawContentTrace(
        id=1,
        title="Test",
        url="https://example.com",
        status="fetched",
        source_name="HN",
        source_type="community",
        fetched_at=NOW,
        events=[],
        topic_id=None,
        topic_title=None,
        dedup_canonical_id=None,
    )
    assert trace.topic_id is None
    assert trace.topic_title is None
    assert trace.dedup_canonical_id is None
