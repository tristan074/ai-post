"""add topics and topic_raw_content tables

Revision ID: 202603040003
Revises: 202603040002
Create Date: 2026-03-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202603040003"
down_revision: str | None = "202603040002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "topics",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("consensus_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("heat_signals", sa.JSON(), nullable=False),
        sa.Column(
            "classification",
            sa.Enum("unknown", "hot", "warm", name="topic_classification_enum", native_enum=False),
            nullable=False,
            server_default="unknown",
        ),
        sa.Column("summary_zh", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "scored",
                "classified",
                "selected",
                "processing",
                "completed",
                name="topic_status_enum",
                native_enum=False,
            ),
            nullable=False,
            server_default="scored",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_topics_status", "topics", ["status"], unique=False)
    op.create_index("ix_topics_consensus_score", "topics", ["consensus_score"], unique=False)

    op.create_table(
        "topic_raw_content",
        sa.Column("topic_id", sa.Integer(), sa.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_content_id", sa.Integer(), sa.ForeignKey("raw_contents.id", ondelete="CASCADE"), nullable=False),
        sa.PrimaryKeyConstraint("topic_id", "raw_content_id"),
    )


def downgrade() -> None:
    op.drop_table("topic_raw_content")
    op.drop_index("ix_topics_consensus_score", table_name="topics")
    op.drop_index("ix_topics_status", table_name="topics")
    op.drop_table("topics")
