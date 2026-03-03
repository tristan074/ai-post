from datetime import datetime

from sqlalchemy import JSON, DateTime, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.models.base import Base


class ContentEvent(Base):
    __tablename__ = "content_events"
    __table_args__ = (Index("ix_content_events_entity_type_entity_id", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    to_status: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    event_metadata: Mapped[dict] = mapped_column("metadata", JSON, nullable=False, insert_default=dict)

    def __repr__(self) -> str:
        etype = f"{self.entity_type}:{self.entity_id}"
        return f"<ContentEvent(id={self.id}, {etype}, {self.from_status}->{self.to_status})>"
