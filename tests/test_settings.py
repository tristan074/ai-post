import os
from unittest.mock import patch

from src.config.settings import Settings, get_settings


class TestSettingsDefaults:
    """Verify all fields have sensible defaults so the app starts without .env."""

    def test_database_url_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.database_url == "sqlite:///data/ai-post.db"

    def test_llm_keys_default_empty(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.minimax_api_key == ""
        assert settings.openai_api_key == ""
        assert settings.anthropic_api_key == ""

    def test_llm_fallback_chain_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.llm_fallback_chain == ["minimax", "openai", "claude"]

    def test_wechat_keys_default_empty(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.wechat_app_id == ""
        assert settings.wechat_app_secret == ""

    def test_cost_threshold_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.monthly_cost_alert_threshold == 200.0

    def test_score_thresholds_default(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.hot_score_threshold == 0.7
        assert settings.warm_score_threshold == 0.3

    def test_clustering_defaults(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.cluster_batch_size == 20
        assert settings.cluster_min_confidence == 0.7
        assert settings.cluster_content_max_chars == 500


class TestSettingsEnvOverride:
    """Verify environment variables override defaults."""

    def test_override_database_url(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://localhost/test"}):
            settings = Settings(_env_file=None)
            assert settings.database_url == "postgresql://localhost/test"

    def test_override_minimax_api_key(self) -> None:
        with patch.dict(os.environ, {"MINIMAX_API_KEY": "sk-test-key"}):
            settings = Settings(_env_file=None)
            assert settings.minimax_api_key == "sk-test-key"

    def test_override_cost_threshold(self) -> None:
        with patch.dict(os.environ, {"MONTHLY_COST_ALERT_THRESHOLD": "500.0"}):
            settings = Settings(_env_file=None)
            assert settings.monthly_cost_alert_threshold == 500.0

    def test_override_fallback_chain(self) -> None:
        with patch.dict(os.environ, {"LLM_FALLBACK_CHAIN": '["openai","claude"]'}):
            settings = Settings(_env_file=None)
            assert settings.llm_fallback_chain == ["openai", "claude"]

    def test_override_clustering_settings(self) -> None:
        with patch.dict(os.environ, {"CLUSTER_BATCH_SIZE": "50", "CLUSTER_MIN_CONFIDENCE": "0.8"}):
            settings = Settings(_env_file=None)
            assert settings.cluster_batch_size == 50
            assert settings.cluster_min_confidence == 0.8


class TestSettingsExtraIgnore:
    """Verify extra='ignore' prevents errors from unknown env vars."""

    def test_extra_env_vars_ignored(self) -> None:
        with patch.dict(os.environ, {"SOME_UNKNOWN_VAR": "value"}):
            settings = Settings(_env_file=None)
            assert not hasattr(settings, "some_unknown_var")


class TestGetSettings:
    """Verify the get_settings() factory function."""

    def test_returns_settings_instance(self) -> None:
        settings = get_settings()
        assert isinstance(settings, Settings)
