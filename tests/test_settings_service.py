import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.setting import Setting
from src.services.settings_service import (
    _mask_api_key,
    _mask_plain_key,
    get_settings,
    update_settings,
)


@pytest.fixture()
def db_session() -> Session:
    """Create an in-memory SQLite session with all tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def db_with_settings(db_session: Session) -> Session:
    """Seed test settings data."""
    settings = [
        Setting(
            key="llm.default_model", value=json.dumps("MiniMax-M2.5"),
            category="llm", description="Default model",
        ),
        Setting(
            key="llm.fallback_chain", value=json.dumps(["minimax", "openai"]),
            category="llm", description="Fallback chain",
        ),
        Setting(
            key="pricing.gpt-4o-mini",
            value=json.dumps({"input": 0.15, "output": 0.60}),
            category="pricing", description="GPT pricing",
        ),
        Setting(
            key="api_keys.openai", value=json.dumps("sk-proj-abc123456xyz"),
            category="api_keys", description="OpenAI key",
        ),
        Setting(
            key="api_keys.anthropic", value=json.dumps(""),
            category="api_keys", description="Anthropic key",
        ),
    ]
    db_session.add_all(settings)
    db_session.commit()
    return db_session


# --- get_settings tests ---


def test_get_settings_returns_all(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings)
    assert len(result.data) == 5


def test_get_settings_filter_by_category(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings, category="llm")
    assert len(result.data) == 2
    assert all(item.category == "llm" for item in result.data)


def test_get_settings_api_keys_masked(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings, category="api_keys")
    openai_item = next(item for item in result.data if item.key == "api_keys.openai")
    # Value should be masked (JSON-encoded masked string)
    assert "****" in openai_item.value
    # Original key should not appear in full
    assert "abc123456" not in openai_item.value


def test_get_settings_api_keys_empty_not_masked(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings, category="api_keys")
    anthropic_item = next(item for item in result.data if item.key == "api_keys.anthropic")
    # Empty string value stays as empty JSON string
    assert anthropic_item.value == json.dumps("")


def test_get_settings_no_category_still_masks_api_keys(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings)
    openai_item = next(item for item in result.data if item.key == "api_keys.openai")
    assert "****" in openai_item.value


def test_get_settings_ordered_by_key(db_with_settings: Session) -> None:
    result = get_settings(db_with_settings)
    keys = [item.key for item in result.data]
    assert keys == sorted(keys)


def test_get_settings_empty_db(db_session: Session) -> None:
    result = get_settings(db_session)
    assert result.data == []


# --- update_settings tests ---


def test_update_settings_normal(db_with_settings: Session) -> None:
    updates = [{"key": "llm.default_model", "value": json.dumps("gpt-4o")}]
    result = update_settings(db_with_settings, updates)
    item = next(item for item in result.data if item.key == "llm.default_model")
    assert item.value == json.dumps("gpt-4o")


def test_update_settings_skip_empty_value(db_with_settings: Session) -> None:
    original = get_settings(db_with_settings, category="llm")
    original_value = next(item for item in original.data if item.key == "llm.default_model").value

    updates = [{"key": "llm.default_model", "value": ""}]
    update_settings(db_with_settings, updates)

    after = get_settings(db_with_settings, category="llm")
    after_value = next(item for item in after.data if item.key == "llm.default_model").value
    assert after_value == original_value


def test_update_settings_skip_none_value(db_with_settings: Session) -> None:
    updates = [{"key": "llm.default_model", "value": None}]
    result = update_settings(db_with_settings, updates)
    # Should return empty since no categories were updated
    assert len(result.data) == 0


def test_update_settings_skip_nonexistent_key(db_with_settings: Session) -> None:
    updates = [{"key": "nonexistent.key", "value": "some_value"}]
    result = update_settings(db_with_settings, updates)
    # No categories updated, so empty result
    assert len(result.data) == 0


def test_update_settings_api_keys_masked_in_response(db_with_settings: Session) -> None:
    updates = [{"key": "api_keys.openai", "value": json.dumps("sk-new-key-abcdef1234")}]
    result = update_settings(db_with_settings, updates)
    openai_item = next(item for item in result.data if item.key == "api_keys.openai")
    assert "****" in openai_item.value


# --- _mask_api_key tests ---


def test_mask_api_key_json_string() -> None:
    value = json.dumps("sk-proj-abc123456xyz")
    result = _mask_api_key(value)
    parsed = json.loads(result)
    assert parsed.startswith("sk-proj-")
    assert parsed.endswith("xyz")  # last 4 chars: 6xyz
    assert "****" in parsed


def test_mask_api_key_plain_string() -> None:
    result = _mask_api_key("sk-proj-abc123456xyz")
    assert result.startswith("sk-proj-")
    assert "****" in result


def test_mask_api_key_empty_string() -> None:
    # Empty string should pass through (mask check happens before calling)
    result = _mask_plain_key("")
    assert result == "****"


# --- _mask_plain_key tests ---


def test_mask_plain_key_with_prefix() -> None:
    result = _mask_plain_key("sk-proj-abc123456xyz")
    assert result == "sk-proj-****6xyz"


def test_mask_plain_key_simple_prefix() -> None:
    result = _mask_plain_key("sk-abc123456xyz")
    assert result == "sk-****6xyz"


def test_mask_plain_key_no_prefix_long() -> None:
    result = _mask_plain_key("1234567890abcdef")
    assert result == "1234****cdef"


def test_mask_plain_key_short_key() -> None:
    result = _mask_plain_key("abcd1234")
    assert result == "****1234"


def test_mask_plain_key_very_short() -> None:
    result = _mask_plain_key("abc")
    assert result == "****"


def test_mask_plain_key_exactly_4() -> None:
    result = _mask_plain_key("abcd")
    assert result == "****abcd"
