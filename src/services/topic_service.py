from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.topic import Topic
from src.schemas.topic import TopicDetail, TopicListItem, TopicListResponse, TopicRawContent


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
