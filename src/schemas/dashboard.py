from datetime import datetime

from pydantic import BaseModel


class PipelineOverview(BaseModel):
    """Pipeline execution status summary."""

    completed_steps: int
    total_steps: int  # always 7
    last_run_at: datetime | None


class TopicStats(BaseModel):
    """Topic statistics for today."""

    new_today: int
    pending: int  # scored + classified
    materials_generated: int


class RecentActivity(BaseModel):
    """Single activity record from content_events."""

    id: int
    entity_type: str
    entity_id: int
    from_status: str | None
    to_status: str
    timestamp: datetime


class SourceStatus(BaseModel):
    """Source health status summary."""

    total_sources: int
    healthy_sources: int
    unhealthy_sources: int
    unhealthy_source_names: list[str]


class DashboardData(BaseModel):
    """Dashboard aggregated data."""

    pipeline_overview: PipelineOverview
    topic_stats: TopicStats
    recent_activities: list[RecentActivity]
    source_status: SourceStatus
