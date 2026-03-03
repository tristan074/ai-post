"""LLM abstraction layer tests: fallback, cost tracking, MockProvider, usage recording."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, LLMUsage
from src.llm.mock_provider import MockProvider
from src.llm.provider import (
    AllProvidersFailedError,
    LLMProvider,
    LLMResponse,
    LLMService,
    Message,
    NoProvidersConfiguredError,
    TokenUsage,
    UsageRecordingError,
    get_llm,
)

PRICING = {
    "mock-model": {"input": 1.00, "output": 2.00},
    "model-a": {"input": 0.50, "output": 1.00},
    "model-b": {"input": 0.30, "output": 0.60},
}


@pytest.fixture()
def db_session_factory():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    return factory


@pytest.fixture()
def db_session(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


class TestMockProvider:
    def test_returns_configured_response(self) -> None:
        provider = MockProvider(response_content="hello world", prompt_tokens=5, completion_tokens=15)
        messages = [Message(role="user", content="test")]
        resp = provider.complete(messages)

        assert resp.content == "hello world"
        assert resp.usage.prompt_tokens == 5
        assert resp.usage.completion_tokens == 15
        assert resp.model == "mock-model"
        assert resp.provider == "mock"

    def test_tracks_call_count_and_messages(self) -> None:
        provider = MockProvider()
        messages = [Message(role="user", content="hi")]
        provider.complete(messages)
        provider.complete(messages)

        assert provider.call_count == 2
        assert provider.last_messages == messages

    def test_raises_configured_exception(self) -> None:
        provider = MockProvider(raise_exception=ConnectionError("timeout"))
        messages = [Message(role="user", content="test")]

        with pytest.raises(ConnectionError, match="timeout"):
            provider.complete(messages)
        assert provider.call_count == 1

    def test_satisfies_llm_provider_protocol(self) -> None:
        provider = MockProvider()
        assert isinstance(provider, LLMProvider)

    def test_configurable_model_name(self) -> None:
        provider = MockProvider(model="custom-model")
        messages = [Message(role="user", content="test")]
        resp = provider.complete(messages)
        assert resp.model == "custom-model"

    def test_passes_kwargs(self) -> None:
        provider = MockProvider()
        messages = [Message(role="user", content="test")]
        provider.complete(messages, temperature=0.5, max_tokens=100)
        assert provider.last_kwargs == {"temperature": 0.5, "max_tokens": 100}


class TestLLMServiceFallback:
    def test_primary_provider_success(self, db_session_factory) -> None:
        primary = MockProvider(model="model-a", response_content="primary ok")
        backup = MockProvider(model="model-b", response_content="backup ok")
        service = LLMService(providers=[primary, backup], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="hello")])

        assert resp.content == "primary ok"
        assert resp.provider == "mock"
        assert primary.call_count == 1
        assert backup.call_count == 0

    def test_fallback_to_second_provider(self, db_session_factory) -> None:
        failing = MockProvider(model="model-a", raise_exception=ConnectionError("api down"))
        backup = MockProvider(model="model-b", response_content="backup ok")
        service = LLMService(providers=[failing, backup], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="hello")])

        assert resp.content == "backup ok"
        assert failing.call_count == 1
        assert backup.call_count == 1

    def test_fallback_through_multiple_providers(self, db_session_factory) -> None:
        p1 = MockProvider(model="model-a", raise_exception=RuntimeError("fail1"))
        p2 = MockProvider(model="model-b", raise_exception=RuntimeError("fail2"))
        p3 = MockProvider(model="mock-model", response_content="third ok")
        service = LLMService(providers=[p1, p2, p3], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="hello")])

        assert resp.content == "third ok"
        assert p1.call_count == 1
        assert p2.call_count == 1
        assert p3.call_count == 1

    def test_all_providers_fail_raises_error(self, db_session_factory) -> None:
        p1 = MockProvider(model="model-a", raise_exception=ConnectionError("fail1"))
        p2 = MockProvider(model="model-b", raise_exception=TimeoutError("fail2"))
        service = LLMService(providers=[p1, p2], session_factory=db_session_factory, pricing=PRICING)

        with pytest.raises(AllProvidersFailedError) as exc_info:
            service.complete([Message(role="user", content="hello")])

        assert len(exc_info.value.errors) == 2
        assert exc_info.value.errors[0][0] == "mock"
        assert "fail1" in str(exc_info.value.errors[0][1])
        assert "fail2" in str(exc_info.value.errors[1][1])

    def test_all_providers_failed_error_message(self) -> None:
        err = AllProvidersFailedError([("minimax", ConnectionError("x")), ("openai", TimeoutError("y"))])
        assert "minimax" in str(err)
        assert "openai" in str(err)


class TestCostCalculation:
    def test_cost_calculated_correctly(self, db_session_factory) -> None:
        provider = MockProvider(model="mock-model", prompt_tokens=1000, completion_tokens=500)
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="test")])

        # cost = (1000 * 1.00 + 500 * 2.00) / 1_000_000 = 0.002
        assert resp.cost == pytest.approx(0.002)

    def test_cost_zero_for_unknown_model(self, db_session_factory) -> None:
        provider = MockProvider(model="unknown-model", prompt_tokens=100, completion_tokens=50)
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="test")])

        assert resp.cost == 0.0

    def test_cost_with_real_pricing(self, db_session_factory) -> None:
        pricing = {"MiniMax-M2.5": {"input": 0.30, "output": 1.10}}
        provider = MockProvider(model="MiniMax-M2.5", prompt_tokens=2000, completion_tokens=800)
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=pricing)

        resp = service.complete([Message(role="user", content="test")])

        # cost = (2000 * 0.30 + 800 * 1.10) / 1_000_000 = 0.00148
        assert resp.cost == pytest.approx(0.00148)


class TestUsageRecording:
    def test_usage_written_to_db(self, db_session_factory, db_session) -> None:
        provider = MockProvider(model="mock-model", prompt_tokens=100, completion_tokens=50)
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        service.complete([Message(role="user", content="test")], call_type="translate", content_ref="article-42")

        rows = db_session.execute(select(LLMUsage)).scalars().all()
        assert len(rows) == 1
        record = rows[0]
        assert record.call_type == "translate"
        assert record.provider == "mock"
        assert record.model == "mock-model"
        assert record.prompt_tokens == 100
        assert record.completion_tokens == 50
        assert record.cost == pytest.approx(0.0002)
        assert record.content_ref == "article-42"
        assert record.duration_ms >= 0

    def test_usage_records_per_call(self, db_session_factory, db_session) -> None:
        provider = MockProvider(model="mock-model")
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        service.complete([Message(role="user", content="one")])
        service.complete([Message(role="user", content="two")])
        service.complete([Message(role="user", content="three")])

        rows = db_session.execute(select(LLMUsage)).scalars().all()
        assert len(rows) == 3

    def test_usage_default_call_type(self, db_session_factory, db_session) -> None:
        provider = MockProvider(model="mock-model")
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        service.complete([Message(role="user", content="test")])

        record = db_session.execute(select(LLMUsage)).scalar_one()
        assert record.call_type == "general"
        assert record.content_ref is None

    def test_fallback_records_successful_provider(self, db_session_factory, db_session) -> None:
        failing = MockProvider(model="model-a", raise_exception=ConnectionError("fail"))
        backup = MockProvider(model="model-b", response_content="ok")
        service = LLMService(providers=[failing, backup], session_factory=db_session_factory, pricing=PRICING)

        service.complete([Message(role="user", content="test")])

        record = db_session.execute(select(LLMUsage)).scalar_one()
        assert record.model == "model-b"

    def test_usage_persist_failure_raises_error(self) -> None:
        class _BadSession:
            def add(self, _item) -> None:
                return None

            def commit(self) -> None:
                raise RuntimeError("db write failed")

            def rollback(self) -> None:
                return None

            def close(self) -> None:
                return None

        provider = MockProvider(model="mock-model")
        service = LLMService(
            providers=[provider],
            session_factory=lambda: _BadSession(),
            pricing=PRICING,
        )

        with pytest.raises(UsageRecordingError, match="Failed to persist LLM usage record"):
            service.complete([Message(role="user", content="test")])


class TestDurationTracking:
    def test_duration_ms_set(self, db_session_factory) -> None:
        provider = MockProvider(model="mock-model")
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        resp = service.complete([Message(role="user", content="test")])

        assert resp.duration_ms >= 0

    def test_duration_recorded_in_db(self, db_session_factory, db_session) -> None:
        provider = MockProvider(model="mock-model")
        service = LLMService(providers=[provider], session_factory=db_session_factory, pricing=PRICING)

        service.complete([Message(role="user", content="test")])

        record = db_session.execute(select(LLMUsage)).scalar_one()
        assert record.duration_ms >= 0


class TestLLMResponseDataclass:
    def test_default_values(self) -> None:
        resp = LLMResponse(
            content="hello",
            usage=TokenUsage(prompt_tokens=10, completion_tokens=20),
            model="test",
            provider="test",
        )
        assert resp.duration_ms == 0
        assert resp.cost == 0.0

    def test_token_usage_fields(self) -> None:
        usage = TokenUsage(prompt_tokens=100, completion_tokens=200)
        assert usage.prompt_tokens == 100
        assert usage.completion_tokens == 200


class TestMessageDataclass:
    def test_message_creation(self) -> None:
        msg = Message(role="user", content="hello")
        assert msg.role == "user"
        assert msg.content == "hello"


class TestGetLLMFactory:
    def test_builds_provider_chain_from_settings_order(self, monkeypatch) -> None:
        import src.llm.provider as provider_module

        class _DummyProvider:
            name = "dummy"

            def __init__(self, api_key: str, model: str = "dummy-model") -> None:
                self.api_key = api_key
                self.model = model

            def complete(self, messages: list[Message], **kwargs) -> LLMResponse:  # noqa: ANN003
                return LLMResponse(
                    content="ok",
                    usage=TokenUsage(prompt_tokens=1, completion_tokens=1),
                    model=self.model,
                    provider=self.name,
                )

        class _Settings:
            llm_fallback_chain = ["openai", "minimax", "claude"]
            openai_api_key = "k-openai"
            minimax_api_key = "k-minimax"
            anthropic_api_key = ""
            llm_pricing = PRICING

        monkeypatch.setattr(provider_module, "_ensure_factories", lambda: None)
        monkeypatch.setattr(
            provider_module,
            "_PROVIDER_FACTORIES",
            {"openai": _DummyProvider, "minimax": _DummyProvider, "claude": _DummyProvider},
        )
        monkeypatch.setattr("src.config.settings.get_settings", lambda: _Settings())

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        monkeypatch.setattr("src.db.session._get_engine", lambda: engine)

        service = get_llm()
        assert len(service.providers) == 2
        assert service.providers[0].api_key == "k-openai"
        assert service.providers[1].api_key == "k-minimax"

    def test_no_provider_config_raises(self, monkeypatch) -> None:
        import src.llm.provider as provider_module

        class _DummyProvider:
            name = "dummy"

            def __init__(self, api_key: str, model: str = "dummy-model") -> None:
                self.api_key = api_key
                self.model = model

            def complete(self, messages: list[Message], **kwargs) -> LLMResponse:  # noqa: ANN003
                return LLMResponse(
                    content="ok",
                    usage=TokenUsage(prompt_tokens=1, completion_tokens=1),
                    model=self.model,
                    provider=self.name,
                )

        class _Settings:
            llm_fallback_chain = ["openai", "minimax"]
            openai_api_key = ""
            minimax_api_key = ""
            anthropic_api_key = ""
            llm_pricing = PRICING

        monkeypatch.setattr(provider_module, "_ensure_factories", lambda: None)
        monkeypatch.setattr(
            provider_module,
            "_PROVIDER_FACTORIES",
            {"openai": _DummyProvider, "minimax": _DummyProvider},
        )
        monkeypatch.setattr("src.config.settings.get_settings", lambda: _Settings())

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        monkeypatch.setattr("src.db.session._get_engine", lambda: engine)

        with pytest.raises(NoProvidersConfiguredError, match="No runnable LLM providers found"):
            get_llm()
