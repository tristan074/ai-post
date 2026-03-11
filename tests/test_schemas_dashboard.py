from datetime import UTC, datetime

from src.schemas.dashboard import (
    DashboardData,
    PipelineOverview,
    RecentActivity,
    SourceStatus,
    TopicStats,
)


def test_pipeline_overview_serialization() -> None:
    now = datetime.now(tz=UTC)
    overview = PipelineOverview(completed_steps=3, total_steps=7, last_run_at=now)
    data = overview.model_dump()
    assert data["completed_steps"] == 3
    assert data["total_steps"] == 7
    assert data["last_run_at"] == now


def test_pipeline_overview_nullable_last_run() -> None:
    overview = PipelineOverview(completed_steps=0, total_steps=7, last_run_at=None)
    assert overview.last_run_at is None


def test_topic_stats_serialization() -> None:
    stats = TopicStats(new_today=5, pending=3, materials_generated=2)
    data = stats.model_dump()
    assert data["new_today"] == 5
    assert data["pending"] == 3
    assert data["materials_generated"] == 2


def test_recent_activity_serialization() -> None:
    now = datetime.now(tz=UTC)
    activity = RecentActivity(
        id=1,
        entity_type="topic",
        entity_id=10,
        from_status="scored",
        to_status="classified",
        timestamp=now,
    )
    data = activity.model_dump()
    assert data["entity_type"] == "topic"
    assert data["from_status"] == "scored"
    assert data["to_status"] == "classified"


def test_recent_activity_nullable_from_status() -> None:
    now = datetime.now(tz=UTC)
    activity = RecentActivity(
        id=1,
        entity_type="topic",
        entity_id=10,
        from_status=None,
        to_status="scored",
        timestamp=now,
    )
    assert activity.from_status is None


def test_source_status_serialization() -> None:
    status = SourceStatus(
        total_sources=5,
        healthy_sources=3,
        unhealthy_sources=2,
        unhealthy_source_names=["bad-rss", "broken-hn"],
    )
    data = status.model_dump()
    assert data["total_sources"] == 5
    assert data["unhealthy_source_names"] == ["bad-rss", "broken-hn"]


def test_dashboard_data_full_serialization() -> None:
    now = datetime.now(tz=UTC)
    dashboard = DashboardData(
        pipeline_overview=PipelineOverview(completed_steps=2, total_steps=7, last_run_at=now),
        topic_stats=TopicStats(new_today=10, pending=5, materials_generated=3),
        recent_activities=[
            RecentActivity(
                id=1,
                entity_type="topic",
                entity_id=1,
                from_status=None,
                to_status="scored",
                timestamp=now,
            )
        ],
        source_status=SourceStatus(
            total_sources=4,
            healthy_sources=4,
            unhealthy_sources=0,
            unhealthy_source_names=[],
        ),
    )
    data = dashboard.model_dump()
    assert "pipeline_overview" in data
    assert "topic_stats" in data
    assert "recent_activities" in data
    assert "source_status" in data
    assert len(data["recent_activities"]) == 1


def test_dashboard_data_from_dict() -> None:
    data = {
        "pipeline_overview": {
            "completed_steps": 0,
            "total_steps": 7,
            "last_run_at": None,
        },
        "topic_stats": {
            "new_today": 0,
            "pending": 0,
            "materials_generated": 0,
        },
        "recent_activities": [],
        "source_status": {
            "total_sources": 0,
            "healthy_sources": 0,
            "unhealthy_sources": 0,
            "unhealthy_source_names": [],
        },
    }
    dashboard = DashboardData.model_validate(data)
    assert dashboard.pipeline_overview.total_steps == 7
    assert dashboard.recent_activities == []
