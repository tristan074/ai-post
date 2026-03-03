from __future__ import annotations

from typing import Any

from src.llm.provider import LLMResponse, Message, TokenUsage


class MockProvider:
    """Configurable mock provider for testing. Can return fixed responses or raise exceptions."""

    name: str = "mock"

    def __init__(
        self,
        *,
        model: str = "mock-model",
        response_content: str = "mock response",
        prompt_tokens: int = 10,
        completion_tokens: int = 20,
        raise_exception: Exception | None = None,
    ) -> None:
        self.model = model
        self._response_content = response_content
        self._prompt_tokens = prompt_tokens
        self._completion_tokens = completion_tokens
        self._raise_exception = raise_exception
        self.call_count = 0
        self.last_messages: list[Message] | None = None
        self.last_kwargs: dict[str, Any] | None = None

    def complete(self, messages: list[Message], **kwargs: Any) -> LLMResponse:
        self.call_count += 1
        self.last_messages = messages
        self.last_kwargs = kwargs

        if self._raise_exception is not None:
            raise self._raise_exception

        return LLMResponse(
            content=self._response_content,
            usage=TokenUsage(
                prompt_tokens=self._prompt_tokens,
                completion_tokens=self._completion_tokens,
            ),
            model=self.model,
            provider=self.name,
        )
