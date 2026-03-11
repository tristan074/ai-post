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


# --- Trace schemas ---


class TraceEvent(BaseModel):
    """Single content_event record in a trace stage."""

    id: int
    entity_type: str
    entity_id: int
    from_status: str | None
    to_status: str
    timestamp: datetime
    metadata: dict


class TraceRawContentItem(BaseModel):
    """Raw content item with source info for trace display."""

    id: int
    source_name: str
    source_type: str
    title: str
    url: str
    fetched_at: datetime
    status: str
    events: list[TraceEvent]


class TraceStage(BaseModel):
    """Single stage in the topic processing trace."""

    stage: str  # "fetch" | "dedup" | "cluster" | "score" | "classify" | "material"
    timestamp: datetime | None  # earliest event timestamp in this stage
    summary: dict  # stage-specific summary data
    events: list[TraceEvent]


class TraceMaterialItem(BaseModel):
    """Material info in trace."""

    id: int
    platform: str
    status: str
    created_at: datetime
    events: list[TraceEvent]


class TopicTrace(BaseModel):
    """Full topic processing trace across all stages."""

    topic_id: int
    consensus_score: float
    classification: str
    status: str
    created_at: datetime
    raw_contents: list[TraceRawContentItem]
    stages: list[TraceStage]
    materials: list[TraceMaterialItem]


class RawContentTrace(BaseModel):
    """Trace for a single raw content: source, dedup, cluster assignment."""

    id: int
    title: str
    url: str
    status: str
    source_name: str
    source_type: str
    fetched_at: datetime
    events: list[TraceEvent]
    topic_id: int | None  # which topic it was clustered into, if any
    topic_title: str | None  # topic summary_zh truncated
    dedup_canonical_id: int | None  # if deduplicated, the canonical record id
