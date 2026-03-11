from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.source import SourceListItem, SourceListResponse

client = TestClient(app)

MOCK_ITEMS = [
    SourceListItem(
        id=1,
        name="TechCrunch",
        source_type="discovery",
        url="https://tc.com/feed",
        enabled=True,
        success_count=8,
        fail_count=2,
        last_success_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
        success_rate=0.8,
    ),
    SourceListItem(
        id=2,
        name="HN",
        source_type="community",
        url="https://hn.com",
        enabled=True,
        success_count=0,
        fail_count=0,
        last_success_at=None,
        success_rate=None,
    ),
]

MOCK_RESPONSE = SourceListResponse(data=MOCK_ITEMS)
MOCK_EMPTY_RESPONSE = SourceListResponse(data=[])


def test_get_sources_returns_200() -> None:
    with patch("src.api.routers.sources.list_sources", return_value=MOCK_RESPONSE):
        response = client.get("/api/v1/sources")
    assert response.status_code == 200


def test_get_sources_json_structure() -> None:
    with patch("src.api.routers.sources.list_sources", return_value=MOCK_RESPONSE):
        response = client.get("/api/v1/sources")
    data = response.json()
    assert "data" in data
    assert len(data["data"]) == 2


def test_get_sources_item_fields() -> None:
    with patch("src.api.routers.sources.list_sources", return_value=MOCK_RESPONSE):
        response = client.get("/api/v1/sources")
    item = response.json()["data"][0]
    expected_fields = {
        "id", "name", "source_type", "url", "enabled",
        "success_count", "fail_count", "last_success_at", "success_rate",
    }
    assert set(item.keys()) == expected_fields


def test_get_sources_snake_case_fields() -> None:
    with patch("src.api.routers.sources.list_sources", return_value=MOCK_RESPONSE):
        response = client.get("/api/v1/sources")
    item = response.json()["data"][0]
    assert "source_type" in item
    assert "success_count" in item
    assert "fail_count" in item
    assert "last_success_at" in item
    assert "success_rate" in item


def test_get_sources_empty() -> None:
    with patch("src.api.routers.sources.list_sources", return_value=MOCK_EMPTY_RESPONSE):
        response = client.get("/api/v1/sources")
    data = response.json()
    assert data == {"data": []}
