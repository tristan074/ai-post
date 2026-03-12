from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.setting import SettingItem, SettingsResponse

client = TestClient(app)

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)

MOCK_LLM_ITEMS = [
    SettingItem(
        key="llm.default_model", value='"MiniMax-M2.5"',
        category="llm", updated_at=NOW, description="Default model",
    ),
    SettingItem(
        key="llm.fallback_chain", value='["minimax", "openai"]',
        category="llm", updated_at=NOW, description="Fallback chain",
    ),
]

MOCK_API_KEY_ITEMS = [
    SettingItem(
        key="api_keys.openai", value='"sk-****6xyz"',
        category="api_keys", updated_at=NOW, description="OpenAI key",
    ),
]

MOCK_ALL_ITEMS = MOCK_LLM_ITEMS + MOCK_API_KEY_ITEMS

MOCK_ALL_RESPONSE = SettingsResponse(data=MOCK_ALL_ITEMS)
MOCK_LLM_RESPONSE = SettingsResponse(data=MOCK_LLM_ITEMS)
MOCK_API_KEYS_RESPONSE = SettingsResponse(data=MOCK_API_KEY_ITEMS)
MOCK_EMPTY_RESPONSE = SettingsResponse(data=[])


def test_get_settings_returns_200() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_ALL_RESPONSE):
        response = client.get("/api/v1/settings")
    assert response.status_code == 200


def test_get_settings_json_structure() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_ALL_RESPONSE):
        response = client.get("/api/v1/settings")
    data = response.json()
    assert "data" in data
    assert len(data["data"]) == 3


def test_get_settings_item_fields() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_ALL_RESPONSE):
        response = client.get("/api/v1/settings")
    item = response.json()["data"][0]
    expected_fields = {"key", "value", "category", "updated_at", "description"}
    assert set(item.keys()) == expected_fields


def test_get_settings_with_category_filter() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_LLM_RESPONSE) as mock:
        response = client.get("/api/v1/settings?category=llm")
    assert response.status_code == 200
    mock.assert_called_once()
    # Verify category was passed through
    call_kwargs = mock.call_args
    assert call_kwargs.kwargs.get("category") == "llm" or (len(call_kwargs.args) > 1 and call_kwargs.args[1] == "llm")


def test_get_settings_api_keys_masked() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_API_KEYS_RESPONSE):
        response = client.get("/api/v1/settings?category=api_keys")
    data = response.json()
    assert len(data["data"]) == 1
    assert "****" in data["data"][0]["value"]


def test_get_settings_empty() -> None:
    with patch("src.api.routers.settings.get_settings", return_value=MOCK_EMPTY_RESPONSE):
        response = client.get("/api/v1/settings")
    data = response.json()
    assert data == {"data": []}


def test_put_settings_returns_200() -> None:
    with patch("src.api.routers.settings.update_settings", return_value=MOCK_LLM_RESPONSE):
        response = client.put(
            "/api/v1/settings",
            json=[{"key": "llm.default_model", "value": '"gpt-4o"'}],
        )
    assert response.status_code == 200


def test_put_settings_json_structure() -> None:
    with patch("src.api.routers.settings.update_settings", return_value=MOCK_LLM_RESPONSE):
        response = client.put(
            "/api/v1/settings",
            json=[{"key": "llm.default_model", "value": '"gpt-4o"'}],
        )
    data = response.json()
    assert "data" in data
    assert len(data["data"]) == 2


def test_put_settings_empty_value_accepted() -> None:
    """Empty values are accepted by the API; the service decides to skip them."""
    with patch("src.api.routers.settings.update_settings", return_value=MOCK_EMPTY_RESPONSE) as mock:
        response = client.put(
            "/api/v1/settings",
            json=[{"key": "llm.default_model", "value": ""}],
        )
    assert response.status_code == 200
    mock.assert_called_once()


def test_put_settings_snake_case_fields() -> None:
    with patch("src.api.routers.settings.update_settings", return_value=MOCK_LLM_RESPONSE):
        response = client.put(
            "/api/v1/settings",
            json=[{"key": "llm.default_model", "value": '"gpt-4o"'}],
        )
    item = response.json()["data"][0]
    assert "updated_at" in item
