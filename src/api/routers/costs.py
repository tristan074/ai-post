from datetime import datetime

from fastapi import APIRouter, Query

from src.api.deps import DbSession
from src.schemas.cost import CostReport
from src.services.cost_service import get_cost_report

router = APIRouter(prefix="/api/v1/costs", tags=["costs"])


@router.get("/report", response_model=CostReport)
def get_cost_report_endpoint(
    db: DbSession,
    date_from: datetime | None = Query(None, description="Start date (inclusive), ISO 8601"),
    date_to: datetime | None = Query(None, description="End date (exclusive), ISO 8601"),
    group_by: str | None = Query(None, description="Group by dimension: call_type or provider"),
) -> CostReport:
    """Get cost report with summary and optional group breakdown."""
    return get_cost_report(db, date_from=date_from, date_to=date_to, group_by=group_by)
