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
