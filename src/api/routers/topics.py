from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from src.api.deps import DbSession
from src.schemas.topic import TopicDetail, TopicListResponse, TopicTrace
from src.services.topic_service import get_topic_detail, get_topic_trace, list_topics

router = APIRouter(prefix="/api/v1/topics", tags=["topics"])


@router.get("", response_model=TopicListResponse)
def get_topics(
    db: DbSession,
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    classification: str | None = Query(default=None, description="Filter by classification: hot, warm"),
    status: str | None = Query(default=None, description="Filter by status"),
    sort_by: str = Query(default="consensus_score", description="Sort field: consensus_score, created_at"),
    sort_order: str = Query(default="desc", description="Sort direction: desc, asc"),
    date_from: datetime | None = Query(default=None, description="Filter from datetime (ISO 8601)"),
    date_to: datetime | None = Query(default=None, description="Filter to datetime (ISO 8601)"),
) -> TopicListResponse:
    """List topics with pagination, filtering, and sorting."""
    # Validate sort_by
    if sort_by not in ("consensus_score", "created_at"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_by: {sort_by}. Must be 'consensus_score' or 'created_at'",
        )
    # Validate sort_order
    if sort_order not in ("desc", "asc"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_order: {sort_order}. Must be 'desc' or 'asc'",
        )
    return list_topics(
        db,
        page=page,
        page_size=page_size,
        classification=classification,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/{topic_id}/trace", response_model=TopicTrace)
def get_topic_trace_endpoint(db: DbSession, topic_id: int) -> TopicTrace:
    """Get full processing trace for a topic."""
    trace = get_topic_trace(db, topic_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Topic {topic_id} not found")
    return trace


@router.get("/{topic_id}", response_model=TopicDetail)
def get_topic(db: DbSession, topic_id: int) -> TopicDetail:
    """Get topic detail by ID."""
    detail = get_topic_detail(db, topic_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Topic {topic_id} not found")
    return detail
