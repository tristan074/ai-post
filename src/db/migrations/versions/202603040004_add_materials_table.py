"""add materials table

Revision ID: 202603040004
Revises: 202603040003
Create Date: 2026-03-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202603040004"
down_revision: str | None = "202603040003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "materials",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("topic_id", sa.Integer(), sa.ForeignKey("topics.id"), nullable=False),
        sa.Column(
            "platform",
            sa.Enum("wechat", "douyin", name="material_platform_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column("content_translated", sa.Text(), nullable=True),
        sa.Column("seo_titles", sa.JSON(), nullable=True),
        sa.Column("images", sa.JSON(), nullable=True),
        sa.Column("ai_density_score", sa.Float(), nullable=True),
        sa.Column("personal_comment", sa.Text(), nullable=True),
        sa.Column("wave_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "status",
            sa.Enum("draft", "reviewed", "approved", "needs_polish", "published", name="material_status_enum", native_enum=False),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_materials_status", "materials", ["status"], unique=False)
    op.create_index("ix_materials_platform", "materials", ["platform"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_materials_platform", table_name="materials")
    op.drop_index("ix_materials_status", table_name="materials")
    op.drop_table("materials")
