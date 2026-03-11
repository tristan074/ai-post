from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.topic import (
    TopicDetail,
    TopicListItem,
    TopicListResponse,
    TopicRawContent,
    TopicTrace,
    TraceEvent,
    TraceRawContentItem,
    TraceStage,
)

client = TestClient(app)

MOCK_ITEMS = [
    TopicListItem(
        id=1,
        title="AI 重大突破话题",
        consensus_score=8.5,
        classification="hot",
        source_count=2,
        status="classified",
        created_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
    ),
    TopicListItem(
        id=2,
        title="Warm topic",
        consensus_score=5.0,
        classification="warm",
        source_count=1,
        status="scored",
        created_at=datetime(2026, 3, 12, 8, 0, 0, tzinfo=UTC),
    ),
]

MOCK_LIST_RESPONSE = TopicListResponse(
    data=MOCK_ITEMS,
    total=2,
    page=1,
    page_size=20,
)

MOCK_EMPTY_RESPONSE = TopicListResponse(
    data=[],
    total=0,
    page=1,
    page_size=20,
)

MOCK_DETAIL = TopicDetail(
    id=1,
    consensus_score=8.5,
    classification="hot",
    source_count=2,
    status="classified",
    summary_zh="AI 重大突破",
    heat_signals={"source_diversity": 0.8, "freshness": 0.6},
    created_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
    updated_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
    raw_contents=[
        TopicRawContent(
            id=1,
            source_name="TechCrunch",
            title="AI Breakthrough",
            url="https://tc.com/1",
            author="Alice",
            published_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
        ),
    ],
)


def test_get_topics_returns_200() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/topics")
    assert response.status_code == 200


def test_get_topics_json_structure() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/topics")
    data = response.json()
    assert "data" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert len(data["data"]) == 2


def test_get_topics_snake_case_fields() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/topics")
    data = response.json()
    item = data["data"][0]
    assert "consensus_score" in item
    assert "source_count" in item
    assert "created_at" in item
    # No camelCase
    assert "consensusScore" not in item
    assert "sourceCount" not in item


def test_get_topics_empty() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_EMPTY_RESPONSE):
        response = client.get("/api/v1/topics")
    data = response.json()
    assert data["data"] == []
    assert data["total"] == 0


def test_get_topics_with_classification_filter() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_LIST_RESPONSE) as mock:
        response = client.get("/api/v1/topics?classification=hot")
    assert response.status_code == 200
    mock.assert_called_once()
    call_kwargs = mock.call_args
    # Verify classification param was passed through
    assert call_kwargs.kwargs["classification"] == "hot"


def test_get_topics_with_pagination() -> None:
    with patch("src.api.routers.topics.list_topics", return_value=MOCK_LIST_RESPONSE) as mock:
        response = client.get("/api/v1/topics?page=2&page_size=5")
    assert response.status_code == 200
    call_kwargs = mock.call_args
    assert call_kwargs.kwargs["page"] == 2
    assert call_kwargs.kwargs["page_size"] == 5


def test_get_topics_invalid_sort_by() -> None:
    response = client.get("/api/v1/topics?sort_by=invalid_field")
    assert response.status_code == 400
    assert "sort_by" in response.json()["detail"]


def test_get_topics_invalid_sort_order() -> None:
    response = client.get("/api/v1/topics?sort_order=invalid")
    assert response.status_code == 400
    assert "sort_order" in response.json()["detail"]


def test_get_topic_detail_returns_200() -> None:
    with patch("src.api.routers.topics.get_topic_detail", return_value=MOCK_DETAIL):
        response = client.get("/api/v1/topics/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["classification"] == "hot"
    assert len(data["raw_contents"]) == 1
    assert data["raw_contents"][0]["source_name"] == "TechCrunch"


def test_get_topic_detail_snake_case() -> None:
    with patch("src.api.routers.topics.get_topic_detail", return_value=MOCK_DETAIL):
        response = client.get("/api/v1/topics/1")
    data = response.json()
    assert "consensus_score" in data
    assert "source_count" in data
    assert "heat_signals" in data
    assert "raw_contents" in data
    assert "source_name" in data["raw_contents"][0]
    assert "published_at" in data["raw_contents"][0]


def test_get_topic_detail_404() -> None:
    with patch("src.api.routers.topics.get_topic_detail", return_value=None):
        response = client.get("/api/v1/topics/99999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


# --- Topic trace endpoint tests ---

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)

MOCK_TRACE = TopicTrace(
    topic_id=1,
    consensus_score=8.5,
    classification="hot",
    status="classified",
    created_at=NOW,
    raw_contents=[
        TraceRawContentItem(
            id=1,
            source_name="TechCrunch",
            source_type="discovery",
            title="AI Breakthrough",
            url="https://tc.com/1",
            fetched_at=NOW,
            status="clustered",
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
            ],
        ),
    ],
    stages=[
        TraceStage(stage="fetch", timestamp=NOW, summary={"source_count": 1}, events=[]),
        TraceStage(stage="score", timestamp=NOW, summary={"consensus_score": 8.5}, events=[]),
    ],
    materials=[],
)


def test_get_topic_trace_returns_200() -> None:
    with patch("src.api.routers.topics.get_topic_trace", return_value=MOCK_TRACE):
        response = client.get("/api/v1/topics/1/trace")
    assert response.status_code == 200
    data = response.json()
    assert data["topic_id"] == 1
    assert data["classification"] == "hot"


def test_get_topic_trace_has_stages_and_raw_contents() -> None:
    with patch("src.api.routers.topics.get_topic_trace", return_value=MOCK_TRACE):
        response = client.get("/api/v1/topics/1/trace")
    data = response.json()
    assert "stages" in data
    assert "raw_contents" in data
    assert len(data["stages"]) == 2
    assert len(data["raw_contents"]) == 1
    assert data["raw_contents"][0]["source_name"] == "TechCrunch"


def test_get_topic_trace_404() -> None:
    with patch("src.api.routers.topics.get_topic_trace", return_value=None):
        response = client.get("/api/v1/topics/99999/trace")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]
