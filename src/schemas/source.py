from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from src.db.models.source import SourceType


class FetchType(StrEnum):
    rss = "rss"
    api = "api"
    web = "web"


class SourceConfig(BaseModel):
    """Single source entry in feeds_config.yaml."""

    name: str
    url: str
    source_type: SourceType
    fetch_type: FetchType
    refresh_interval: int
    priority: int
    enabled: bool = Field(default=True)


class FeedsConfigFile(BaseModel):
    """Root schema for feeds_config.yaml validation."""

    sources: list[SourceConfig]


class SourceListItem(BaseModel):
    """Single source item for API response."""

    id: int
    name: str
    source_type: str
    url: str
    enabled: bool
    success_count: int
    fail_count: int
    last_success_at: datetime | None
    success_rate: float | None  # success_count / (success_count + fail_count), None if no attempts


class SourceListResponse(BaseModel):
    """Source list response."""

    data: list[SourceListItem]
