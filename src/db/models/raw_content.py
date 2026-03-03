from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.models.base import Base


class RawContentStatus(StrEnum):
    fetched = "fetched"
    deduplicated = "deduplicated"
    clustered = "clustered"


class RawContent(Base):
    __tablename__ = "raw_contents"
    __table_args__ = (
        Index("ix_raw_contents_url", "url", unique=True),
        Index("ix_raw_contents_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, insert_default=dict)
    status: Mapped[RawContentStatus] = mapped_column(
        SqlEnum(RawContentStatus, name="raw_content_status_enum", native_enum=False),
        nullable=False,
        default=RawContentStatus.fetched,
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    source = relationship("Source")

    def __repr__(self) -> str:
        return f"<RawContent(id={self.id}, title={self.title!r}, status={self.status})>"
