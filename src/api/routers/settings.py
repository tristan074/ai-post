from fastapi import APIRouter

from src.api.deps import DbSession
from src.schemas.setting import SettingsResponse, SettingUpdate
from src.services.settings_service import get_settings, update_settings

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


@router.get("", response_model=SettingsResponse)
def get_all_settings(db: DbSession, category: str | None = None) -> SettingsResponse:
    """Get settings, optionally filtered by category.

    Category values: llm, pricing, api_keys.
    API keys are automatically masked in the response.
    """
    return get_settings(db, category=category)


@router.put("", response_model=SettingsResponse)
def update_all_settings(db: DbSession, updates: list[SettingUpdate]) -> SettingsResponse:
    """Batch update settings. Empty values are skipped."""
    return update_settings(db, [u.model_dump() for u in updates])
