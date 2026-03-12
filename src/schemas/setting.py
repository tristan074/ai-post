from datetime import datetime

from pydantic import BaseModel


class SettingItem(BaseModel):
    """Single setting item for API response."""

    key: str
    value: str | None  # JSON encoded string
    category: str
    updated_at: datetime
    description: str | None


class SettingUpdate(BaseModel):
    """Single setting update for API request."""

    key: str
    value: str  # JSON encoded string


class SettingsResponse(BaseModel):
    """Settings list API response."""

    data: list[SettingItem]
