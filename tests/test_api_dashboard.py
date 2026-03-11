from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.dashboard import (
    DashboardData,
    PipelineOverview,
    RecentActivity,
    SourceStatus,
    TopicStats,
)

client = TestClient(app)

MOCK_DATA = DashboardData(
    pipeline_overview=PipelineOverview(completed_steps=0, total_steps=7, last_run_at=None),
    topic_stats=TopicStats(new_today=0, pending=0, materials_generated=0),
    recent_activities=[],
    source_status=SourceStatus(
        total_sources=0,
        healthy_sources=0,
        unhealthy_sources=0,
        unhealthy_source_names=[],
    ),
)

MOCK_DATA_WITH_ACTIVITIES = DashboardData(
    pipeline_overview=PipelineOverview(
        completed_steps=3,
        total_steps=7,
        last_run_at=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC).isoformat(),
    ),
    topic_stats=TopicStats(new_today=5, pending=3, materials_generated=2),
    recent_activities=[
        RecentActivity(
            id=1,
            entity_type="topic",
            entity_id=10,
            from_status="scored",
            to_status="classified",
            timestamp=datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC),
        ),
    ],
    source_status=SourceStatus(
        total_sources=5,
        healthy_sources=4,
        unhealthy_sources=1,
        unhealthy_source_names=["bad-rss"],
    ),
)


def test_get_dashboard_returns_200() -> None:
    with patch("src.api.routers.dashboard.get_dashboard_data", return_value=MOCK_DATA):
        response = client.get("/api/v1/dashboard")
    assert response.status_code == 200


def test_get_dashboard_json_structure() -> None:
    with patch("src.api.routers.dashboard.get_dashboard_data", return_value=MOCK_DATA):
        response = client.get("/api/v1/dashboard")
    data = response.json()
    assert "pipeline_overview" in data
    assert "topic_stats" in data
    assert "recent_activities" in data
    assert "source_status" in data


def test_get_dashboard_snake_case_fields() -> None:
    with patch("src.api.routers.dashboard.get_dashboard_data", return_value=MOCK_DATA):
        response = client.get("/api/v1/dashboard")
    data = response.json()
    assert "completed_steps" in data["pipeline_overview"]
    assert "total_steps" in data["pipeline_overview"]
    assert "last_run_at" in data["pipeline_overview"]
    assert "new_today" in data["topic_stats"]
    assert "materials_generated" in data["topic_stats"]
    assert "total_sources" in data["source_status"]
    assert "unhealthy_source_names" in data["source_status"]


def test_get_dashboard_default_values() -> None:
    with patch("src.api.routers.dashboard.get_dashboard_data", return_value=MOCK_DATA):
        response = client.get("/api/v1/dashboard")
    data = response.json()
    assert data["pipeline_overview"]["completed_steps"] == 0
    assert data["pipeline_overview"]["total_steps"] == 7
    assert data["topic_stats"]["new_today"] == 0
    assert data["recent_activities"] == []
    assert data["source_status"]["total_sources"] == 0


def test_get_dashboard_with_data() -> None:
    with patch(
        "src.api.routers.dashboard.get_dashboard_data", return_value=MOCK_DATA_WITH_ACTIVITIES
    ):
        response = client.get("/api/v1/dashboard")
    data = response.json()
    assert data["pipeline_overview"]["completed_steps"] == 3
    assert data["topic_stats"]["new_today"] == 5
    assert len(data["recent_activities"]) == 1
    assert data["recent_activities"][0]["entity_type"] == "topic"
    assert data["source_status"]["unhealthy_source_names"] == ["bad-rss"]
