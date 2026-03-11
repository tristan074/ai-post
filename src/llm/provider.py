from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from loguru import logger


@dataclass
class Message:
    role: str
    content: str


@dataclass
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int


@dataclass
class LLMResponse:
    content: str
    usage: TokenUsage
    model: str
    provider: str
    duration_ms: int = 0
    cost: float = 0.0


class AllProvidersFailedError(Exception):
    """Raised when every provider in the fallback chain has failed."""

    def __init__(self, errors: list[tuple[str, Exception]]) -> None:
        self.errors = errors
        details = "; ".join(f"{name}: {err}" for name, err in errors)
        super().__init__(f"All providers failed: {details}")


class NoProvidersConfiguredError(Exception):
    """Raised when fallback chain resolves to zero runnable providers."""


class UsageRecordingError(RuntimeError):
    """Raised when LLM usage persistence fails."""


@runtime_checkable
class LLMProvider(Protocol):
    """Unified interface for LLM providers. Implementations must expose name/model attributes."""

    name: str
    model: str

    def complete(self, messages: list[Message], **kwargs: Any) -> LLMResponse: ...


class LLMService:
    """Orchestrates LLM calls with fallback chain, automatic cost tracking, and usage recording."""

    def __init__(
        self,
        providers: list[LLMProvider],
        session_factory: Any,
        pricing: dict[str, dict[str, float]],
    ) -> None:
        self.providers = providers
        self.session_factory = session_factory
        self.pricing = pricing

    def complete(
        self,
        messages: list[Message],
        call_type: str = "general",
        content_ref: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        errors: list[tuple[str, Exception]] = []

        for provider in self.providers:
            start = time.monotonic()
            try:
                response = provider.complete(messages, **kwargs)
            except Exception as exc:
                logger.warning("Provider {} failed: {}", provider.name, exc)
                errors.append((provider.name, exc))
                continue

            response.duration_ms = int((time.monotonic() - start) * 1000)
            response.cost = self._calculate_cost(response.model, response.usage)
            self._record_usage(response, call_type, content_ref)
            return response

        raise AllProvidersFailedError(errors)

    def _calculate_cost(self, model: str, usage: TokenUsage) -> float:
        prices = self.pricing.get(model)
        if not prices:
            logger.warning("No pricing found for model {}, cost=0", model)
            return 0.0
        input_cost = usage.prompt_tokens * prices.get("input", 0.0) / 1_000_000
        output_cost = usage.completion_tokens * prices.get("output", 0.0) / 1_000_000
        return round(input_cost + output_cost, 8)

    def _record_usage(self, response: LLMResponse, call_type: str, content_ref: str | None) -> None:
        from src.db.models.llm_usage import LLMUsage

        max_retries = 3
        for attempt in range(max_retries):
            session = self.session_factory()
            try:
                record = LLMUsage(
                    call_type=call_type,
                    provider=response.provider,
                    model=response.model,
                    prompt_tokens=response.usage.prompt_tokens,
                    completion_tokens=response.usage.completion_tokens,
                    cost=response.cost,
                    duration_ms=response.duration_ms,
                    content_ref=content_ref,
                )
                session.add(record)
                session.commit()
                return
            except Exception as exc:
                session.rollback()
                if attempt < max_retries - 1:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                logger.warning("Failed to persist LLM usage after {} retries: {}", max_retries, exc)
            finally:
                session.close()


_PROVIDER_FACTORIES: dict[str, type] = {}
_KEY_MAP = {
    "minimax": "minimax_api_key",
    "openai": "openai_api_key",
    "claude": "anthropic_api_key",
}


def _ensure_factories() -> None:
    if _PROVIDER_FACTORIES:
        return

    from src.llm.claude_provider import ClaudeProvider
    from src.llm.minimax import MiniMaxProvider
    from src.llm.openai_provider import OpenAIProvider

    _PROVIDER_FACTORIES["minimax"] = MiniMaxProvider
    _PROVIDER_FACTORIES["openai"] = OpenAIProvider
    _PROVIDER_FACTORIES["claude"] = ClaudeProvider


def get_llm() -> LLMService:
    """Build an LLMService with fallback providers from project settings."""
    from sqlalchemy.orm import Session, sessionmaker

    from src.config.settings import get_settings
    from src.db.session import _get_engine

    _ensure_factories()
    settings = get_settings()

    providers: list[LLMProvider] = []
    for name in settings.llm_fallback_chain:
        factory = _PROVIDER_FACTORIES.get(name)
        if factory is None:
            continue
        api_key = getattr(settings, _KEY_MAP.get(name, ""), "")
        if not api_key:
            continue
        providers.append(factory(api_key=api_key))  # type: ignore[call-arg]

    if not providers:
        raise NoProvidersConfiguredError("No runnable LLM providers found. Check fallback chain and API keys.")

    session_factory = sessionmaker(bind=_get_engine(), autocommit=False, autoflush=False, class_=Session)
    return LLMService(providers=providers, session_factory=session_factory, pricing=settings.llm_pricing)
