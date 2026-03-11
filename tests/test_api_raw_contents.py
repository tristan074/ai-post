from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.topic import RawContentTrace, TraceEvent

client = TestClient(app)

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)

MOCK_RC_TRACE = RawContentTrace(
    id=1,
    title="AI Breakthrough",
    url="https://tc.com/1",
    status="clustered",
    source_name="TechCrunch",
    source_type="discovery",
    fetched_at=NOW,
    events=[
        TraceEvent(
            id=1,
            entity_type="raw_content",
            entity_id=1,
            from_status=None,
            to_status="fetched",
            timestamp=NOW,
            metadata={},
        ),
        TraceEvent(
            id=2,
            entity_type="raw_content",
            entity_id=1,
            from_status="fetched",
            to_status="clustered",
            timestamp=NOW,
            metadata={"topic_id": 5, "reason": "cluster_assigned"},
        ),
    ],
    topic_id=5,
    topic_title="AI 重大突破",
    dedup_canonical_id=None,
)


def test_get_raw_content_trace_returns_200() -> None:
    with patch(
        "src.api.routers.raw_contents.get_raw_content_trace",
        return_value=MOCK_RC_TRACE,
    ):
        response = client.get("/api/v1/raw-contents/1/trace")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["source_name"] == "TechCrunch"


def test_get_raw_content_trace_has_events_and_topic(
) -> None:
    with patch(
        "src.api.routers.raw_contents.get_raw_content_trace",
        return_value=MOCK_RC_TRACE,
    ):
        response = client.get("/api/v1/raw-contents/1/trace")
    data = response.json()
    assert "events" in data
    assert "topic_id" in data
    assert "source_name" in data
    assert len(data["events"]) == 2
    assert data["topic_id"] == 5


def test_get_raw_content_trace_404() -> None:
    with patch(
        "src.api.routers.raw_contents.get_raw_content_trace",
        return_value=None,
    ):
        response = client.get("/api/v1/raw-contents/99999/trace")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


def test_get_raw_content_trace_snake_case_fields() -> None:
    with patch(
        "src.api.routers.raw_contents.get_raw_content_trace",
        return_value=MOCK_RC_TRACE,
    ):
        response = client.get("/api/v1/raw-contents/1/trace")
    data = response.json()
    assert "source_name" in data
    assert "source_type" in data
    assert "fetched_at" in data
    assert "topic_id" in data
    assert "topic_title" in data
    assert "dedup_canonical_id" in data
    # No camelCase
    assert "sourceName" not in data
    assert "topicId" not in data
