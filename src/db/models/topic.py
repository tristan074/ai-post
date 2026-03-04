from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Index, Integer, Table, Text, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.models.base import Base


class TopicStatus(StrEnum):
    scored = "scored"
    classified = "classified"
    selected = "selected"
    processing = "processing"
    completed = "completed"


class TopicClassification(StrEnum):
    unknown = "unknown"
    hot = "hot"
    warm = "warm"


topic_raw_content = Table(
    "topic_raw_content",
    Base.metadata,
    Column("topic_id", ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True),
    Column("raw_content_id", ForeignKey("raw_contents.id", ondelete="CASCADE"), primary_key=True),
)


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (
        Index("ix_topics_status", "status"),
        Index("ix_topics_consensus_score", "consensus_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consensus_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    source_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    heat_signals: Mapped[dict] = mapped_column(JSON, nullable=False, insert_default=dict)
    classification: Mapped[TopicClassification] = mapped_column(
        SqlEnum(TopicClassification, name="topic_classification_enum", native_enum=False),
        nullable=False,
        default=TopicClassification.unknown,
    )
    summary_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TopicStatus] = mapped_column(
        SqlEnum(TopicStatus, name="topic_status_enum", native_enum=False),
        nullable=False,
        default=TopicStatus.scored,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    raw_contents = relationship("RawContent", secondary=topic_raw_content, lazy="selectin")

    def __repr__(self) -> str:
        return f"<Topic(id={self.id}, source_count={self.source_count}, status={self.status})>"
