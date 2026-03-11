from datetime import UTC, datetime

from src.schemas.source import SourceListItem, SourceListResponse


def test_source_list_item_serialization() -> None:
    item = SourceListItem(
        id=1,
        name="TechCrunch",
        source_type="discovery",
        url="https://tc.com/feed",
        enabled=True,
        success_count=8,
        fail_count=2,
        last_success_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
        success_rate=0.8,
    )
    data = item.model_dump()
    assert data["id"] == 1
    assert data["name"] == "TechCrunch"
    assert data["source_type"] == "discovery"
    assert data["success_rate"] == 0.8
    assert data["last_success_at"] is not None


def test_source_list_item_success_rate_none() -> None:
    item = SourceListItem(
        id=2,
        name="HN",
        source_type="community",
        url="https://hn.com",
        enabled=True,
        success_count=0,
        fail_count=0,
        last_success_at=None,
        success_rate=None,
    )
    data = item.model_dump()
    assert data["success_rate"] is None
    assert data["last_success_at"] is None


def test_source_list_response_data_list() -> None:
    items = [
        SourceListItem(
            id=1,
            name="A",
            source_type="discovery",
            url="https://a.com",
            enabled=True,
            success_count=5,
            fail_count=5,
            last_success_at=None,
            success_rate=0.5,
        ),
    ]
    resp = SourceListResponse(data=items)
    data = resp.model_dump()
    assert len(data["data"]) == 1
    assert data["data"][0]["name"] == "A"


def test_source_list_response_empty() -> None:
    resp = SourceListResponse(data=[])
    data = resp.model_dump()
    assert data["data"] == []
