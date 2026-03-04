from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "sqlite:///data/ai-post.db"

    # LLM Providers
    minimax_api_key: str = ""
    minimax_group_id: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # LLM Fallback Chain Order
    llm_fallback_chain: list[str] = Field(default_factory=lambda: ["minimax", "openai", "claude"])

    # LLM Model Pricing (USD per 1M tokens)
    llm_pricing: dict[str, dict[str, float]] = Field(
        default_factory=lambda: {
            "MiniMax-M2.5": {"input": 0.30, "output": 1.10},
            "gpt-4o-mini": {"input": 0.15, "output": 0.60},
            "claude-haiku-4.5-20250514": {"input": 1.00, "output": 5.00},
        }
    )

    # WeChat Official Account
    wechat_app_id: str = ""
    wechat_app_secret: str = ""

    # Cost Alert
    monthly_cost_alert_threshold: float = 200.0

    # Hot/Warm Classification Thresholds
    hot_score_threshold: float = 0.7
    warm_score_threshold: float = 0.3

    # Dedup Settings
    dedup_title_similarity_threshold: float = 85.0
    dedup_time_window_hours: int = 72

    # Clustering Settings
    cluster_batch_size: int = 20
    cluster_min_confidence: float = 0.7
    cluster_content_max_chars: int = 500

    # Scoring Settings
    scoring_source_weight_single: float = 1.0
    scoring_source_weight_double: float = 2.5
    scoring_source_weight_multi: float = 5.0
    scoring_hn_weight: float = 2.0
    scoring_hn_max_points: int = 500
    scoring_newsletter_weight: float = 1.5
    scoring_techmeme_weight: float = 3.0
    scoring_trigger_weight: float = 4.0
    scoring_diversity_weight: float = 1.0

    # Summarize Settings
    summarize_max_content_chars: int = 2000
    summarize_target_length: int = 200


def get_settings() -> Settings:
    return Settings()
