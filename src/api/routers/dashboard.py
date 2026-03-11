from fastapi import APIRouter

from src.api.deps import DbSession
from src.schemas.dashboard import DashboardData
from src.services.dashboard_service import get_dashboard_data

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardData)
def get_dashboard(db: DbSession) -> DashboardData:
    """Get aggregated dashboard data."""
    return get_dashboard_data(db)
