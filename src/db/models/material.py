from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.models.base import Base


class MaterialPlatform(StrEnum):
    wechat = "wechat"
    douyin = "douyin"


class MaterialStatus(StrEnum):
    draft = "draft"
    reviewed = "reviewed"
    approved = "approved"
    needs_polish = "needs_polish"
    published = "published"


class Material(Base):
    __tablename__ = "materials"
    __table_args__ = (
        Index("ix_materials_status", "status"),
        Index("ix_materials_platform", "platform"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"), nullable=False)
    platform: Mapped[MaterialPlatform] = mapped_column(
        SqlEnum(MaterialPlatform, name="material_platform_enum", native_enum=False),
        nullable=False,
    )
    content_translated: Mapped[str | None] = mapped_column(Text, nullable=True)
    seo_titles: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    images: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_density_score: Mapped[float | None] = mapped_column(nullable=True)
    personal_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    wave_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[MaterialStatus] = mapped_column(
        SqlEnum(MaterialStatus, name="material_status_enum", native_enum=False),
        nullable=False,
        default=MaterialStatus.draft,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    topic = relationship("Topic")

    def __repr__(self) -> str:
        return f"<Material(id={self.id}, topic_id={self.topic_id}, platform={self.platform}, status={self.status})>"
