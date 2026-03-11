from fastapi import APIRouter

from src.api.deps import DbSession
from src.schemas.source import SourceListResponse
from src.services.source_service import list_sources

router = APIRouter(prefix="/api/v1/sources", tags=["sources"])


@router.get("", response_model=SourceListResponse)
def get_sources(db: DbSession) -> SourceListResponse:
    """List all sources with status and success rate."""
    return list_sources(db)
