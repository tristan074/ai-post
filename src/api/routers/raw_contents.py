from fastapi import APIRouter, HTTPException

from src.api.deps import DbSession
from src.schemas.topic import RawContentTrace
from src.services.topic_service import get_raw_content_trace

router = APIRouter(prefix="/api/v1/raw-contents", tags=["raw-contents"])


@router.get("/{raw_content_id}/trace", response_model=RawContentTrace)
def get_raw_content_trace_endpoint(
    db: DbSession, raw_content_id: int
) -> RawContentTrace:
    """Get trace for a single raw content: source, dedup, cluster assignment."""
    trace = get_raw_content_trace(db, raw_content_id)
    if not trace:
        raise HTTPException(
            status_code=404, detail=f"RawContent {raw_content_id} not found"
        )
    return trace
