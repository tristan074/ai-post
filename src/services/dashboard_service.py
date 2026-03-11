from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.api.tasks import get_all_step_statuses
from src.db.models.content_event import ContentEvent
from src.db.models.material import Material
from src.db.models.source import Source
from src.db.models.topic import Topic, TopicStatus
from src.schemas.dashboard import (
    DashboardData,
    PipelineOverview,
    RecentActivity,
    SourceStatus,
    TopicStats,
)

PIPELINE_STEPS = [
    "fetch_rss",
    "fetch_hn",
    "dedup",
    "cluster",
    "score",
    "summarize",
    "classify",
]


def get_dashboard_data(db: Session) -> DashboardData:
    """Aggregate dashboard data from multiple tables."""
    return DashboardData(
        pipeline_overview=_get_pipeline_overview(),
        topic_stats=_get_topic_stats(db),
        recent_activities=_get_recent_activities(db),
        source_status=_get_source_status(db),
    )


def _get_pipeline_overview() -> PipelineOverview:
    """Get pipeline step completion status from in-memory task store."""
    step_statuses = get_all_step_statuses()
    completed = sum(
        1
        for step in PIPELINE_STEPS
        if step in step_statuses and step_statuses[step]["status"] == "completed"
    )
    # Find last run time across all steps
    last_run_at = None
    for step in PIPELINE_STEPS:
        if step in step_statuses and step_statuses[step].get("finished_at"):
            finished = step_statuses[step]["finished_at"]
            if last_run_at is None or finished > last_run_at:
                last_run_at = finished
    return PipelineOverview(
        completed_steps=completed,
        total_steps=len(PIPELINE_STEPS),
        last_run_at=last_run_at,
    )


def _get_topic_stats(db: Session) -> TopicStats:
    """Get topic statistics for today."""
    # Use naive UTC datetime for SQLite compatibility
    today_start = datetime.now(tz=UTC).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )

    # New topics created today
    new_today = (
        db.scalar(select(func.count(Topic.id)).where(Topic.created_at >= today_start)) or 0
    )

    # Pending topics (scored or classified, not yet selected/processing/completed)
    pending = (
        db.scalar(
            select(func.count(Topic.id)).where(
                Topic.status.in_([TopicStatus.scored, TopicStatus.classified])
            )
        )
        or 0
    )

    # Materials generated today
    materials_generated = (
        db.scalar(
            select(func.count(Material.id)).where(Material.created_at >= today_start)
        )
        or 0
    )

    return TopicStats(
        new_today=new_today,
        pending=pending,
        materials_generated=materials_generated,
    )


def _get_recent_activities(db: Session, limit: int = 10) -> list[RecentActivity]:
    """Get most recent content events."""
    stmt = select(ContentEvent).order_by(ContentEvent.timestamp.desc()).limit(limit)
    events = db.scalars(stmt).all()
    return [
        RecentActivity(
            id=e.id,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            from_status=e.from_status,
            to_status=e.to_status,
            timestamp=e.timestamp,
        )
        for e in events
    ]


def _get_source_status(db: Session) -> SourceStatus:
    """Get source health summary."""
    sources = db.scalars(select(Source).where(Source.enabled == True)).all()  # noqa: E712
    total = len(sources)
    unhealthy = []
    for s in sources:
        # A source is unhealthy if fail_count > success_count
        if s.fail_count > s.success_count:
            unhealthy.append(s.name)
    return SourceStatus(
        total_sources=total,
        healthy_sources=total - len(unhealthy),
        unhealthy_sources=len(unhealthy),
        unhealthy_source_names=unhealthy,
    )
