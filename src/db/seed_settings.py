import json

from sqlalchemy.orm import Session

from src.db.models.setting import Setting

DEFAULT_SETTINGS = [
    # LLM configuration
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
    # Pricing configuration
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
    # API Keys (placeholder)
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


def seed_default_settings(db: Session) -> int:
    """Insert default settings if they don't exist.

    Returns the number of settings inserted.
    """
    inserted = 0
    for item in DEFAULT_SETTINGS:
        existing = db.get(Setting, item["key"])
        if existing is None:
            db.add(Setting(**item))
            inserted += 1
    db.commit()
    return inserted
