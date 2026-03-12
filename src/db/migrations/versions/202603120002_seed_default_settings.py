"""Seed default settings data.

Revision ID: 202603120002
Revises: 202603120001
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "202603120002"
down_revision = "202603120001"
branch_labels = None
depends_on = None

settings_table = sa.table(
    "settings",
    sa.column("key", sa.String),
    sa.column("value", sa.Text),
    sa.column("category", sa.String),
    sa.column("description", sa.String),
)

DEFAULT_KEYS = [
    "llm.default_model",
    "llm.fallback_chain",
    "pricing.MiniMax-M2.5",
    "pricing.gpt-4o-mini",
    "pricing.claude-opus-4.6",
    "api_keys.minimax",
    "api_keys.openai",
    "api_keys.anthropic",
]

DEFAULT_ROWS = [
    {
        "key": "llm.default_model",
        "value": json.dumps("MiniMax-M2.5"),
        "category": "llm",
        "description": "Default LLM model for all operations",
    },
    {
        "key": "llm.fallback_chain",
        "value": json.dumps(["minimax", "openai", "claude"]),
        "category": "llm",
        "description": "LLM provider fallback order",
    },
    {
        "key": "pricing.MiniMax-M2.5",
        "value": json.dumps({"input": 0.30, "output": 1.10}),
        "category": "pricing",
        "description": "MiniMax M2.5 pricing (USD per 1M tokens)",
    },
    {
        "key": "pricing.gpt-4o-mini",
        "value": json.dumps({"input": 0.15, "output": 0.60}),
        "category": "pricing",
        "description": "GPT-4o-mini pricing (USD per 1M tokens)",
    },
    {
        "key": "pricing.claude-opus-4.6",
        "value": json.dumps({"input": 5.00, "output": 25.00}),
        "category": "pricing",
        "description": "Claude Opus 4.6 pricing (USD per 1M tokens)",
    },
    {
        "key": "api_keys.minimax",
        "value": json.dumps(""),
        "category": "api_keys",
        "description": "MiniMax API key",
    },
    {
        "key": "api_keys.openai",
        "value": json.dumps(""),
        "category": "api_keys",
        "description": "OpenAI API key",
    },
    {
        "key": "api_keys.anthropic",
        "value": json.dumps(""),
        "category": "api_keys",
        "description": "Anthropic API key",
    },
]


def upgrade() -> None:
    op.bulk_insert(settings_table, DEFAULT_ROWS)


def downgrade() -> None:
    op.execute(
        settings_table.delete().where(settings_table.c.key.in_(DEFAULT_KEYS))
    )
