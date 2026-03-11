from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.content_event import ContentEvent
from src.db.models.material import Material, MaterialPlatform
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicStatus
from src.services.dashboard_service import (
    _get_pipeline_overview,
    _get_recent_activities,
    _get_source_status,
    _get_topic_stats,
    get_dashboard_data,
)


@pytest.fixture()
def db_session() -> Session:
    """Create an in-memory SQLite session with all tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


def _make_topic(
    db: Session,
    status: TopicStatus = TopicStatus.scored,
    created_at: datetime | None = None,
) -> Topic:
    topic = Topic(status=status)
    if created_at:
        topic.created_at = created_at
    db.add(topic)
    db.flush()
    return topic


def _make_material(
    db: Session,
    topic_id: int,
    created_at: datetime | None = None,
) -> Material:
    mat = Material(topic_id=topic_id, platform=MaterialPlatform.wechat)
    if created_at:
        mat.created_at = created_at
    db.add(mat)
    db.flush()
    return mat


def _make_source(
    db: Session,
    name: str,
    enabled: bool = True,
    success_count: int = 10,
    fail_count: int = 0,
) -> Source:
    source = Source(
        name=name,
        url="https://example.com",
        source_type=SourceType.discovery,
        enabled=enabled,
        success_count=success_count,
        fail_count=fail_count,
    )
    db.add(source)
    db.flush()
    return source


def _make_event(
    db: Session,
    entity_type: str = "topic",
    entity_id: int = 1,
    from_status: str | None = None,
    to_status: str = "scored",
    timestamp: datetime | None = None,
) -> ContentEvent:
    event = ContentEvent(
        entity_type=entity_type,
        entity_id=entity_id,
        from_status=from_status,
        to_status=to_status,
    )
    if timestamp:
        event.timestamp = timestamp
    db.add(event)
    db.flush()
    return event


def test_get_topic_stats_counts_today(db_session: Session) -> None:
    now = datetime.now(tz=UTC)
    yesterday = now - timedelta(days=1)

    # Today's topics
    _make_topic(db_session, TopicStatus.scored, created_at=now)
    _make_topic(db_session, TopicStatus.classified, created_at=now)
    # Yesterday's topic
    _make_topic(db_session, TopicStatus.scored, created_at=yesterday)

    stats = _get_topic_stats(db_session)
    assert stats.new_today == 2
    # All scored + classified regardless of creation date
    assert stats.pending == 3


def test_get_topic_stats_materials_today(db_session: Session) -> None:
    now = datetime.now(tz=UTC)
    yesterday = now - timedelta(days=1)

    topic = _make_topic(db_session)
    _make_material(db_session, topic.id, created_at=now)
    _make_material(db_session, topic.id, created_at=now)
    _make_material(db_session, topic.id, created_at=yesterday)

    stats = _get_topic_stats(db_session)
    assert stats.materials_generated == 2


def test_get_topic_stats_empty_db(db_session: Session) -> None:
    stats = _get_topic_stats(db_session)
    assert stats.new_today == 0
    assert stats.pending == 0
    assert stats.materials_generated == 0


def test_get_recent_activities_order_and_limit(db_session: Session) -> None:
    now = datetime.now(tz=UTC)
    # Create 12 events
    for i in range(12):
        _make_event(
            db_session,
            entity_id=i,
            to_status=f"status_{i}",
            timestamp=now - timedelta(minutes=12 - i),
        )

    activities = _get_recent_activities(db_session)
    assert len(activities) == 10
    # Most recent first
    assert activities[0].entity_id == 11
    assert activities[9].entity_id == 2


def test_get_recent_activities_empty(db_session: Session) -> None:
    activities = _get_recent_activities(db_session)
    assert activities == []


def test_get_source_status_identifies_unhealthy(db_session: Session) -> None:
    _make_source(db_session, "good-rss", success_count=10, fail_count=2)
    _make_source(db_session, "bad-rss", success_count=1, fail_count=5)
    _make_source(db_session, "disabled-rss", enabled=False, success_count=0, fail_count=10)

    status = _get_source_status(db_session)
    assert status.total_sources == 2  # only enabled
    assert status.healthy_sources == 1
    assert status.unhealthy_sources == 1
    assert "bad-rss" in status.unhealthy_source_names


def test_get_source_status_all_healthy(db_session: Session) -> None:
    _make_source(db_session, "rss-1", success_count=10, fail_count=0)
    _make_source(db_session, "rss-2", success_count=5, fail_count=3)

    status = _get_source_status(db_session)
    assert status.unhealthy_sources == 0
    assert status.unhealthy_source_names == []


def test_get_source_status_empty(db_session: Session) -> None:
    status = _get_source_status(db_session)
    assert status.total_sources == 0


def test_get_pipeline_overview_no_tasks() -> None:
    with patch("src.services.dashboard_service.get_all_step_statuses", return_value={}):
        overview = _get_pipeline_overview()
    assert overview.completed_steps == 0
    assert overview.total_steps == 7
    assert overview.last_run_at is None


def test_get_pipeline_overview_some_completed() -> None:
    now = datetime.now(tz=UTC).isoformat()
    statuses = {
        "fetch_rss": {"status": "completed", "finished_at": now},
        "fetch_hn": {"status": "completed", "finished_at": now},
        "dedup": {"status": "running", "finished_at": None},
    }
    with patch("src.services.dashboard_service.get_all_step_statuses", return_value=statuses):
        overview = _get_pipeline_overview()
    assert overview.completed_steps == 2
    assert overview.last_run_at is not None


def test_get_dashboard_data_returns_complete(db_session: Session) -> None:
    with patch("src.services.dashboard_service.get_all_step_statuses", return_value={}):
        data = get_dashboard_data(db_session)
    assert data.pipeline_overview.total_steps == 7
    assert data.topic_stats.new_today == 0
    assert data.recent_activities == []
    assert data.source_status.total_sources == 0
