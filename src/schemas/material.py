from datetime import datetime

from pydantic import BaseModel


class MaterialTopicInfo(BaseModel):
    """Topic basic info embedded in material detail."""

    id: int
    consensus_score: float
    classification: str
    source_count: int
    summary_zh: str | None


class MaterialListItem(BaseModel):
    """Single material item in list response."""

    id: int
    topic_id: int
    platform: str
    content_translated_preview: str | None  # first 100 chars
    seo_titles: list[str] | None
    images_count: int
    ai_density_score: float | None
    status: str
    created_at: datetime
    updated_at: datetime


class MaterialListResponse(BaseModel):
    """Paginated material list response."""

    data: list[MaterialListItem]
    total: int
    page: int
    page_size: int


class MaterialDetail(BaseModel):
    """Full material detail with topic info."""

    id: int
    topic_id: int
    platform: str
    content_translated: str | None
    seo_titles: list[str] | None
    images: list[dict] | None  # [{original_url, local_path, filename}]
    ai_density_score: float | None
    personal_comment: str | None
    wave_number: int
    status: str
    created_at: datetime
    updated_at: datetime
    topic: MaterialTopicInfo | None


class MaterialUpdate(BaseModel):
    """Partial update for material fields."""

    content_translated: str | None = None
    seo_titles: list[str] | None = None
    personal_comment: str | None = None


class GenerateMaterialRequest(BaseModel):
    """Request body for POST /materials/generate."""

    topic_ids: list[int]


class MaterialTaskResponse(BaseModel):
    """Response for background task trigger endpoints."""

    task_id: str
    status: str  # "started" | "already_running"
    topic_count: int | None = None
