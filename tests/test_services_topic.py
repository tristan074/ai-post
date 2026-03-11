from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicClassification, TopicStatus, topic_raw_content
from src.services.topic_service import _topic_to_list_item, get_topic_detail, list_topics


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
def db_with_topics(db_session: Session) -> Session:
    """Create test data with topics, raw_contents, and sources."""
    now = datetime.now(tz=UTC).replace(tzinfo=None)

    # Create sources
    source1 = Source(name="TechCrunch", url="https://tc.com/feed", source_type=SourceType.discovery)
    source2 = Source(name="HN", url="https://hn.com", source_type=SourceType.community)
    db_session.add_all([source1, source2])
    db_session.flush()

    # Create raw_contents
    rc1 = RawContent(
        source_id=source1.id,
        title="AI Breakthrough",
        url="https://tc.com/1",
        content_text="Content text 1",
        author="Alice",
        published_at=now,
        status=RawContentStatus.clustered,
    )
    rc2 = RawContent(
        source_id=source2.id,
        title="Same AI Story on HN",
        url="https://hn.com/1",
        content_text="Content text 2",
        author=None,
        published_at=now,
        status=RawContentStatus.clustered,
    )
    rc3 = RawContent(
        source_id=source1.id,
        title="Warm Topic Article",
        url="https://tc.com/2",
        content_text="Content text 3",
        status=RawContentStatus.clustered,
    )
    db_session.add_all([rc1, rc2, rc3])
    db_session.flush()

    # Create topics
    topic1 = Topic(
        consensus_score=8.5,
        source_count=2,
        heat_signals={"source_diversity": 0.8, "freshness": 0.6},
        classification=TopicClassification.hot,
        summary_zh="某 AI 公司发布了一项重大技术突破，引发业界广泛关注",
        status=TopicStatus.classified,
        created_at=now,
        updated_at=now,
    )
    topic2 = Topic(
        consensus_score=5.0,
        source_count=1,
        heat_signals={"source_diversity": 0.3},
        classification=TopicClassification.warm,
        summary_zh=None,
        status=TopicStatus.scored,
        created_at=now - timedelta(hours=2),
        updated_at=now - timedelta(hours=2),
    )
    topic3 = Topic(
        consensus_score=9.0,
        source_count=3,
        heat_signals={"source_diversity": 0.9, "freshness": 0.8},
        classification=TopicClassification.hot,
        summary_zh="另一项热门话题",
        status=TopicStatus.scored,
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )
    db_session.add_all([topic1, topic2, topic3])
    db_session.flush()

    # Create topic_raw_content associations
    db_session.execute(
        topic_raw_content.insert().values(
            [
                {"topic_id": topic1.id, "raw_content_id": rc1.id},
                {"topic_id": topic1.id, "raw_content_id": rc2.id},
                {"topic_id": topic2.id, "raw_content_id": rc3.id},
            ]
        )
    )
    db_session.commit()

    return db_session


# --- list_topics tests ---


def test_list_topics_default_pagination(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics)
    assert result.page == 1
    assert result.page_size == 20
    assert result.total == 3
    assert len(result.data) == 3


def test_list_topics_filter_classification_hot(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, classification="hot")
    assert result.total == 2
    assert all(item.classification == "hot" for item in result.data)


def test_list_topics_filter_classification_warm(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, classification="warm")
    assert result.total == 1
    assert result.data[0].classification == "warm"


def test_list_topics_filter_status(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, status="scored")
    assert result.total == 2
    assert all(item.status == "scored" for item in result.data)


def test_list_topics_filter_date_range(db_with_topics: Session) -> None:
    now = datetime.now(tz=UTC)
    # Only topics created in last 30 minutes
    result = list_topics(
        db_with_topics,
        date_from=now - timedelta(minutes=30),
    )
    assert result.total == 1  # only topic1 (created at "now")


def test_list_topics_sort_by_created_at_asc(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, sort_by="created_at", sort_order="asc")
    assert len(result.data) == 3
    # Oldest first
    for i in range(len(result.data) - 1):
        assert result.data[i].created_at <= result.data[i + 1].created_at


def test_list_topics_sort_by_consensus_score_desc(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, sort_by="consensus_score", sort_order="desc")
    assert len(result.data) == 3
    # Highest score first
    assert result.data[0].consensus_score == 9.0
    assert result.data[1].consensus_score == 8.5
    assert result.data[2].consensus_score == 5.0


def test_list_topics_pagination(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, page=1, page_size=2)
    assert result.total == 3
    assert len(result.data) == 2
    assert result.page == 1
    assert result.page_size == 2


def test_list_topics_pagination_page_2(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, page=2, page_size=2)
    assert result.total == 3
    assert len(result.data) == 1
    assert result.page == 2


def test_list_topics_page_size_cap(db_with_topics: Session) -> None:
    result = list_topics(db_with_topics, page_size=200)
    assert result.page_size == 100  # capped at 100


def test_list_topics_empty_db(db_session: Session) -> None:
    result = list_topics(db_session)
    assert result.total == 0
    assert result.data == []
    assert result.page == 1
    assert result.page_size == 20


# --- _topic_to_list_item tests ---


def test_topic_to_list_item_title_truncation(db_with_topics: Session) -> None:
    # Create a topic with a long summary_zh
    long_summary = "这" * 100  # 100 Chinese chars
    topic = Topic(
        consensus_score=5.0,
        source_count=1,
        heat_signals={},
        classification=TopicClassification.hot,
        summary_zh=long_summary,
        status=TopicStatus.scored,
    )
    db_with_topics.add(topic)
    db_with_topics.flush()

    item = _topic_to_list_item(topic)
    assert len(item.title) == 83  # 80 chars + "..."
    assert item.title.endswith("...")


def test_topic_to_list_item_title_no_truncation(db_with_topics: Session) -> None:
    topic = Topic(
        consensus_score=5.0,
        source_count=1,
        heat_signals={},
        classification=TopicClassification.hot,
        summary_zh="短标题",
        status=TopicStatus.scored,
    )
    db_with_topics.add(topic)
    db_with_topics.flush()

    item = _topic_to_list_item(topic)
    assert item.title == "短标题"


def test_topic_to_list_item_title_fallback_raw_content(db_with_topics: Session) -> None:
    # topic2 has summary_zh=None and is associated with rc3 "Warm Topic Article"
    from sqlalchemy import select

    topic2 = db_with_topics.scalars(
        select(Topic).where(Topic.classification == TopicClassification.warm)
    ).first()
    item = _topic_to_list_item(topic2)
    assert item.title == "Warm Topic Article"


def test_topic_to_list_item_title_fallback_no_raw_content(db_session: Session) -> None:
    topic = Topic(
        consensus_score=1.0,
        source_count=0,
        heat_signals={},
        classification=TopicClassification.unknown,
        summary_zh=None,
        status=TopicStatus.scored,
    )
    db_session.add(topic)
    db_session.flush()

    item = _topic_to_list_item(topic)
    assert item.title == f"Topic #{topic.id}"


# --- get_topic_detail tests ---


def test_get_topic_detail_found(db_with_topics: Session) -> None:
    from sqlalchemy import select

    topic = db_with_topics.scalars(
        select(Topic).where(Topic.classification == TopicClassification.hot).limit(1)
    ).first()

    detail = get_topic_detail(db_with_topics, topic.id)
    assert detail is not None
    assert detail.id == topic.id
    assert detail.consensus_score == 8.5
    assert detail.classification == "hot"
    assert detail.status == "classified"
    assert detail.summary_zh is not None
    assert len(detail.raw_contents) == 2


def test_get_topic_detail_not_found(db_with_topics: Session) -> None:
    detail = get_topic_detail(db_with_topics, 99999)
    assert detail is None


def test_get_topic_detail_raw_contents_source_name(db_with_topics: Session) -> None:
    from sqlalchemy import select

    topic = db_with_topics.scalars(
        select(Topic).where(Topic.classification == TopicClassification.hot).limit(1)
    ).first()

    detail = get_topic_detail(db_with_topics, topic.id)
    source_names = {rc.source_name for rc in detail.raw_contents}
    assert "TechCrunch" in source_names
    assert "HN" in source_names


def test_get_topic_detail_heat_signals(db_with_topics: Session) -> None:
    from sqlalchemy import select

    topic = db_with_topics.scalars(
        select(Topic).where(Topic.classification == TopicClassification.hot).limit(1)
    ).first()

    detail = get_topic_detail(db_with_topics, topic.id)
    assert isinstance(detail.heat_signals, dict)
    assert "source_diversity" in detail.heat_signals
    assert detail.heat_signals["source_diversity"] == 0.8
