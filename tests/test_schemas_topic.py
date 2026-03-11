from datetime import UTC, datetime

from src.schemas.topic import TopicDetail, TopicListItem, TopicListResponse, TopicRawContent


def test_topic_raw_content_serialization() -> None:
    rc = TopicRawContent(
        id=1,
        source_name="TechCrunch",
        title="AI Breakthrough",
        url="https://tc.com/1",
        author="John",
        published_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
    )
    assert rc.id == 1
    assert rc.source_name == "TechCrunch"
    assert rc.title == "AI Breakthrough"
    assert rc.url == "https://tc.com/1"
    assert rc.author == "John"


def test_topic_raw_content_nullable_fields() -> None:
    rc = TopicRawContent(
        id=1,
        source_name="HN",
        title="Story",
        url="https://hn.com/1",
        author=None,
        published_at=None,
    )
    assert rc.author is None
    assert rc.published_at is None


def test_topic_list_item_serialization() -> None:
    item = TopicListItem(
        id=1,
        title="AI breakthrough summary",
        consensus_score=8.5,
        classification="hot",
        source_count=3,
        status="classified",
        created_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
    )
    data = item.model_dump()
    assert data["id"] == 1
    assert data["title"] == "AI breakthrough summary"
    assert data["consensus_score"] == 8.5
    assert data["classification"] == "hot"
    assert data["source_count"] == 3
    assert data["status"] == "classified"
    assert "created_at" in data


def test_topic_list_response_structure() -> None:
    items = [
        TopicListItem(
            id=i,
            title=f"Topic {i}",
            consensus_score=float(i),
            classification="hot",
            source_count=1,
            status="scored",
            created_at=datetime(2026, 3, 12, tzinfo=UTC),
        )
        for i in range(3)
    ]
    resp = TopicListResponse(data=items, total=10, page=1, page_size=3)
    assert len(resp.data) == 3
    assert resp.total == 10
    assert resp.page == 1
    assert resp.page_size == 3


def test_topic_list_response_empty() -> None:
    resp = TopicListResponse(data=[], total=0, page=1, page_size=20)
    assert resp.data == []
    assert resp.total == 0


def test_topic_detail_with_raw_contents() -> None:
    rc = TopicRawContent(
        id=1,
        source_name="TechCrunch",
        title="AI Story",
        url="https://tc.com/1",
        author="Alice",
        published_at=datetime(2026, 3, 12, tzinfo=UTC),
    )
    detail = TopicDetail(
        id=1,
        consensus_score=9.0,
        classification="hot",
        source_count=2,
        status="classified",
        summary_zh="AI 重大突破",
        heat_signals={"source_diversity": 0.8, "freshness": 0.6},
        created_at=datetime(2026, 3, 12, tzinfo=UTC),
        updated_at=datetime(2026, 3, 12, tzinfo=UTC),
        raw_contents=[rc],
    )
    assert detail.id == 1
    assert len(detail.raw_contents) == 1
    assert detail.heat_signals["source_diversity"] == 0.8
    assert detail.summary_zh == "AI 重大突破"


def test_topic_detail_summary_zh_nullable() -> None:
    detail = TopicDetail(
        id=1,
        consensus_score=5.0,
        classification="warm",
        source_count=1,
        status="scored",
        summary_zh=None,
        heat_signals={},
        created_at=datetime(2026, 3, 12, tzinfo=UTC),
        updated_at=datetime(2026, 3, 12, tzinfo=UTC),
        raw_contents=[],
    )
    assert detail.summary_zh is None
    assert detail.raw_contents == []
