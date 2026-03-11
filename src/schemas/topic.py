from datetime import datetime

from pydantic import BaseModel


class TopicRawContent(BaseModel):
    """Raw content associated with a topic."""

    id: int
    source_name: str
    title: str
    url: str
    author: str | None
    published_at: datetime | None


class TopicListItem(BaseModel):
    """Single topic item in list response."""

    id: int
    title: str  # summary_zh truncated to 80 chars, fallback to raw_content title
    consensus_score: float
    classification: str  # "hot" | "warm" | "unknown"
    source_count: int
    status: str
    created_at: datetime


class TopicListResponse(BaseModel):
    """Paginated topic list response."""

    data: list[TopicListItem]
    total: int
    page: int
    page_size: int


class TopicDetail(BaseModel):
    """Full topic detail with related raw contents and scoring signals."""

    id: int
    consensus_score: float
    classification: str
    source_count: int
    status: str
    summary_zh: str | None
    heat_signals: dict
    created_at: datetime
    updated_at: datetime
    raw_contents: list[TopicRawContent]
