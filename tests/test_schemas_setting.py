from datetime import UTC, datetime

from src.schemas.setting import SettingItem, SettingsResponse, SettingUpdate


def test_setting_item_serialization() -> None:
    now = datetime.now(tz=UTC)
    item = SettingItem(
        key="llm.default_model",
        value='{"model": "minimax"}',
        category="llm",
        updated_at=now,
        description="Default LLM model",
    )
    data = item.model_dump()
    assert data["key"] == "llm.default_model"
    assert data["value"] == '{"model": "minimax"}'
    assert data["category"] == "llm"
    assert data["updated_at"] == now
    assert data["description"] == "Default LLM model"


def test_setting_item_nullable_fields() -> None:
    now = datetime.now(tz=UTC)
    item = SettingItem(
        key="test.key",
        value=None,
        category="test",
        updated_at=now,
        description=None,
    )
    assert item.value is None
    assert item.description is None


def test_setting_item_from_dict() -> None:
    data = {
        "key": "scoring.threshold",
        "value": "0.7",
        "category": "scoring",
        "updated_at": "2026-03-12T10:00:00Z",
        "description": None,
    }
    item = SettingItem.model_validate(data)
    assert item.key == "scoring.threshold"
    assert item.value == "0.7"


def test_setting_update_validation() -> None:
    update = SettingUpdate(key="llm.default_model", value='{"model": "gpt-4o-mini"}')
    assert update.key == "llm.default_model"
    assert update.value == '{"model": "gpt-4o-mini"}'


def test_setting_update_from_dict() -> None:
    data = {"key": "scoring.threshold", "value": "0.8"}
    update = SettingUpdate.model_validate(data)
    assert update.key == "scoring.threshold"
    assert update.value == "0.8"


def test_settings_response_serialization() -> None:
    now = datetime.now(tz=UTC)
    items = [
        SettingItem(
            key="llm.default_model",
            value='"MiniMax-M2.5"',
            category="llm",
            updated_at=now,
            description="Default model",
        ),
    ]
    resp = SettingsResponse(data=items)
    data = resp.model_dump()
    assert len(data["data"]) == 1
    assert data["data"][0]["key"] == "llm.default_model"
    assert data["data"][0]["category"] == "llm"


def test_settings_response_empty() -> None:
    resp = SettingsResponse(data=[])
    data = resp.model_dump()
    assert data["data"] == []
