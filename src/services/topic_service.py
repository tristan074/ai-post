from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.material import Material
from src.db.models.raw_content import RawContent
from src.db.models.topic import Topic, topic_raw_content
from src.schemas.topic import (
    RawContentTrace,
    TopicDetail,
    TopicListItem,
    TopicListResponse,
    TopicRawContent,
    TopicTrace,
    TraceEvent,
    TraceMaterialItem,
    TraceRawContentItem,
    TraceStage,
)


def list_topics(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    classification: str | None = None,
    status: str | None = None,
    sort_by: str = "consensus_score",
    sort_order: str = "desc",
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> TopicListResponse:
    """List topics with pagination, filtering, and sorting.

    Args:
        db: SQLAlchemy session.
        page: Page number (1-based).
        page_size: Items per page (max 100).
        classification: Filter by classification (hot/warm).
        status: Filter by status.
        sort_by: Sort field (consensus_score or created_at).
        sort_order: Sort direction (desc or asc).
        date_from: Filter topics created from this datetime.
        date_to: Filter topics created until this datetime.
    """
    page_size = min(page_size, 100)

    # Build base query
    base_query = select(Topic)

    # Apply filters
    if classification:
        base_query = base_query.where(Topic.classification == classification)
    if status:
        base_query = base_query.where(Topic.status == status)
    if date_from:
        base_query = base_query.where(Topic.created_at >= date_from)
    if date_to:
        base_query = base_query.where(Topic.created_at <= date_to)

    # Count total (same filters, no pagination)
    count_query = select(func.count()).select_from(base_query.subquery())
    total = db.scalar(count_query) or 0

    # Apply sorting
    sort_column = Topic.consensus_score if sort_by == "consensus_score" else Topic.created_at
    if sort_order == "asc":
        base_query = base_query.order_by(sort_column.asc())
    else:
        base_query = base_query.order_by(sort_column.desc())

    # Apply pagination
    offset = (page - 1) * page_size
    base_query = base_query.offset(offset).limit(page_size)

    # Execute
    topics = db.scalars(base_query).all()

    # Convert to response items
    items = [_topic_to_list_item(t) for t in topics]

    return TopicListResponse(
        data=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def _topic_to_list_item(topic: Topic) -> TopicListItem:
    """Convert a Topic ORM object to TopicListItem schema.

    Title logic: use summary_zh truncated to 80 chars. If summary_zh is None/empty,
    use the first associated raw_content's title.
    """
    title = ""
    if topic.summary_zh:
        title = topic.summary_zh[:80]
        if len(topic.summary_zh) > 80:
            title += "..."
    elif topic.raw_contents:
        # Fallback: use first raw_content's title
        title = topic.raw_contents[0].title
    else:
        title = f"Topic #{topic.id}"

    return TopicListItem(
        id=topic.id,
        title=title,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        source_count=topic.source_count,
        status=topic.status.value,
        created_at=topic.created_at,
    )


def get_topic_detail(db: Session, topic_id: int) -> TopicDetail | None:
    """Get full topic detail including associated raw contents.

    Args:
        db: SQLAlchemy session.
        topic_id: Topic primary key.

    Returns:
        TopicDetail or None if not found.
    """
    topic = db.get(Topic, topic_id)
    if not topic:
        return None

    # Build raw_contents list with source name
    raw_content_items = []
    for rc in topic.raw_contents:
        # rc.source is lazy loaded via relationship("Source") on RawContent model
        source_name = rc.source.name if rc.source else "Unknown"
        raw_content_items.append(
            TopicRawContent(
                id=rc.id,
                source_name=source_name,
                title=rc.title,
                url=rc.url,
                author=rc.author,
                published_at=rc.published_at,
            )
        )

    return TopicDetail(
        id=topic.id,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        source_count=topic.source_count,
        status=topic.status.value,
        summary_zh=topic.summary_zh,
        heat_signals=topic.heat_signals,
        created_at=topic.created_at,
        updated_at=topic.updated_at,
        raw_contents=raw_content_items,
    )


# --- Trace functions ---


def get_topic_trace(db: Session, topic_id: int) -> TopicTrace | None:
    """Get full processing trace for a topic across all pipeline stages.

    Args:
        db: SQLAlchemy session.
        topic_id: Topic primary key.

    Returns:
        TopicTrace or None if topic not found.
    """
    topic = db.get(Topic, topic_id)
    if not topic:
        return None

    # 1. Collect raw_content IDs associated with this topic
    rc_ids = [rc.id for rc in topic.raw_contents]

    # 2. Query all content_events for these raw_contents
    rc_events = _query_events(db, entity_type="raw_content", entity_ids=rc_ids)

    # 3. Query all content_events for this topic
    topic_events = _query_events(db, entity_type="topic", entity_ids=[topic_id])

    # 4. Query materials for this topic
    materials = list(
        db.scalars(select(Material).where(Material.topic_id == topic_id)).all()
    )
    material_ids = [m.id for m in materials]
    material_events = (
        _query_events(db, entity_type="material", entity_ids=material_ids)
        if material_ids
        else []
    )

    # 5. Build raw_content trace items
    raw_content_items = _build_raw_content_items(topic, rc_events)

    # 6. Build stages
    stages = _build_stages(topic, rc_events, topic_events, material_events)

    # 7. Build material items
    material_items = _build_material_items(materials, material_events)

    return TopicTrace(
        topic_id=topic.id,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        status=topic.status.value,
        created_at=topic.created_at,
        raw_contents=raw_content_items,
        stages=stages,
        materials=material_items,
    )


def get_raw_content_trace(db: Session, raw_content_id: int) -> RawContentTrace | None:
    """Get trace for a single raw content: source info, dedup result, cluster assignment.

    Args:
        db: SQLAlchemy session.
        raw_content_id: RawContent primary key.

    Returns:
        RawContentTrace or None if not found.
    """
    rc = db.get(RawContent, raw_content_id)
    if not rc:
        return None

    # Get source info
    source_name = rc.source.name if rc.source else "Unknown"
    source_type = rc.source.source_type.value if rc.source else "unknown"

    # Get all events for this raw_content
    events = _query_events(db, entity_type="raw_content", entity_ids=[raw_content_id])

    # Find topic assignment via topic_raw_content junction table
    topic_id = None
    topic_title = None
    stmt = (
        select(Topic)
        .join(topic_raw_content, Topic.id == topic_raw_content.c.topic_id)
        .where(topic_raw_content.c.raw_content_id == raw_content_id)
    )
    assigned_topic = db.scalars(stmt).first()
    if assigned_topic:
        topic_id = assigned_topic.id
        if assigned_topic.summary_zh:
            topic_title = assigned_topic.summary_zh[:80]
            if len(assigned_topic.summary_zh) > 80:
                topic_title += "..."
        else:
            topic_title = f"Topic #{assigned_topic.id}"

    # Find dedup canonical_id from events metadata
    dedup_canonical_id = None
    for evt in events:
        if evt.to_status == "deduplicated" and evt.event_metadata.get("canonical_id"):
            dedup_canonical_id = evt.event_metadata["canonical_id"]
            break

    return RawContentTrace(
        id=rc.id,
        title=rc.title,
        url=rc.url,
        status=rc.status.value,
        source_name=source_name,
        source_type=source_type,
        fetched_at=rc.fetched_at,
        events=[_event_to_schema(e) for e in events],
        topic_id=topic_id,
        topic_title=topic_title,
        dedup_canonical_id=dedup_canonical_id,
    )


# --- Trace helper functions ---


def _query_events(
    db: Session, *, entity_type: str, entity_ids: list[int]
) -> list[ContentEvent]:
    """Query content_events for given entity type and IDs.

    Uses IN clause for batch loading. Returns events ordered by timestamp asc.
    """
    if not entity_ids:
        return []
    stmt = (
        select(ContentEvent)
        .where(
            ContentEvent.entity_type == entity_type,
            ContentEvent.entity_id.in_(entity_ids),
        )
        .order_by(ContentEvent.timestamp.asc())
    )
    return list(db.scalars(stmt).all())


def _event_to_schema(event: ContentEvent) -> TraceEvent:
    """Convert ContentEvent ORM object to TraceEvent schema."""
    return TraceEvent(
        id=event.id,
        entity_type=event.entity_type,
        entity_id=event.entity_id,
        from_status=event.from_status,
        to_status=event.to_status,
        timestamp=event.timestamp,
        metadata=event.event_metadata,
    )


def _build_raw_content_items(
    topic: Topic, rc_events: list[ContentEvent]
) -> list[TraceRawContentItem]:
    """Build raw content items with their events for trace display."""
    # Group events by entity_id
    events_by_rc: dict[int, list[ContentEvent]] = {}
    for evt in rc_events:
        events_by_rc.setdefault(evt.entity_id, []).append(evt)

    items = []
    for rc in topic.raw_contents:
        source_name = rc.source.name if rc.source else "Unknown"
        source_type = rc.source.source_type.value if rc.source else "unknown"
        rc_event_list = events_by_rc.get(rc.id, [])
        items.append(
            TraceRawContentItem(
                id=rc.id,
                source_name=source_name,
                source_type=source_type,
                title=rc.title,
                url=rc.url,
                fetched_at=rc.fetched_at,
                status=rc.status.value,
                events=[_event_to_schema(e) for e in rc_event_list],
            )
        )
    return items


def _build_stages(
    topic: Topic,
    rc_events: list[ContentEvent],
    topic_events: list[ContentEvent],
    material_events: list[ContentEvent],
) -> list[TraceStage]:
    """Build ordered list of trace stages from events.

    Stages order: fetch -> dedup -> cluster -> score -> classify -> material.
    Each stage groups relevant events and produces a summary.
    """
    stages: list[TraceStage] = []

    # --- Fetch stage: raw_content events with to_status="fetched" ---
    fetch_events = [e for e in rc_events if e.to_status == "fetched"]
    if fetch_events:
        stages.append(
            TraceStage(
                stage="fetch",
                timestamp=fetch_events[0].timestamp,
                summary={
                    "source_count": len({e.entity_id for e in fetch_events}),
                },
                events=[_event_to_schema(e) for e in fetch_events],
            )
        )

    # --- Dedup stage: raw_content events with to_status="deduplicated" ---
    dedup_events = [e for e in rc_events if e.to_status == "deduplicated"]
    if dedup_events:
        stages.append(
            TraceStage(
                stage="dedup",
                timestamp=dedup_events[0].timestamp,
                summary={
                    "deduplicated_count": len(dedup_events),
                    "reasons": list(
                        {e.event_metadata.get("reason", "") for e in dedup_events}
                    ),
                },
                events=[_event_to_schema(e) for e in dedup_events],
            )
        )

    # --- Cluster stage: raw_content events with to_status="clustered" ---
    cluster_events = [e for e in rc_events if e.to_status == "clustered"]
    if cluster_events:
        batch_ids = list(
            {
                e.event_metadata.get("cluster_batch_id", "")
                for e in cluster_events
                if e.event_metadata.get("cluster_batch_id")
            }
        )
        stages.append(
            TraceStage(
                stage="cluster",
                timestamp=cluster_events[0].timestamp,
                summary={
                    "raw_content_count": len(cluster_events),
                    "cluster_batch_ids": batch_ids,
                },
                events=[_event_to_schema(e) for e in cluster_events],
            )
        )

    # --- Score stage: topic events with to_status="scored" ---
    score_events = [e for e in topic_events if e.to_status == "scored"]
    if score_events:
        stages.append(
            TraceStage(
                stage="score",
                timestamp=score_events[0].timestamp,
                summary={
                    "consensus_score": topic.consensus_score,
                    "heat_signals": topic.heat_signals,
                    "score_event_count": len(score_events),
                },
                events=[_event_to_schema(e) for e in score_events],
            )
        )

    # --- Classify stage: topic events with to_status="classified" ---
    classify_events = [e for e in topic_events if e.to_status == "classified"]
    if classify_events:
        stages.append(
            TraceStage(
                stage="classify",
                timestamp=classify_events[0].timestamp,
                summary={
                    "classification": topic.classification.value,
                    "consensus_score": topic.consensus_score,
                },
                events=[_event_to_schema(e) for e in classify_events],
            )
        )

    # --- Material stage: material events ---
    if material_events:
        stages.append(
            TraceStage(
                stage="material",
                timestamp=material_events[0].timestamp,
                summary={
                    "material_count": len({e.entity_id for e in material_events}),
                },
                events=[_event_to_schema(e) for e in material_events],
            )
        )

    return stages


def _build_material_items(
    materials: list[Material], material_events: list[ContentEvent]
) -> list[TraceMaterialItem]:
    """Build material items with their events for trace display."""
    events_by_mid: dict[int, list[ContentEvent]] = {}
    for evt in material_events:
        events_by_mid.setdefault(evt.entity_id, []).append(evt)

    return [
        TraceMaterialItem(
            id=m.id,
            platform=m.platform.value,
            status=m.status.value,
            created_at=m.created_at,
            events=[_event_to_schema(e) for e in events_by_mid.get(m.id, [])],
        )
        for m in materials
    ]
