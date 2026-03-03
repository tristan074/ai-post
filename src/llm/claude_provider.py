from __future__ import annotations

from typing import Any

import httpx
from loguru import logger

from src.llm.provider import LLMResponse, Message, TokenUsage

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-haiku-4.5-20250514"


class ClaudeProvider:
    """Anthropic Claude Messages API provider via httpx (no SDK)."""

    name: str = "claude"

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL) -> None:
        self.model = model
        self._api_key = api_key

    def complete(self, messages: list[Message], **kwargs: Any) -> LLMResponse:
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        # Claude API requires system message as a top-level field, not in messages array
        system_text: str | None = None
        api_messages: list[dict[str, str]] = []
        for m in messages:
            if m.role == "system":
                system_text = m.content
            else:
                api_messages.append({"role": m.role, "content": m.content})

        body: dict[str, Any] = {
            "model": self.model,
            "max_tokens": kwargs.pop("max_tokens", 4096),
            "messages": api_messages,
        }
        if system_text:
            body["system"] = system_text
        body.update(kwargs)

        with httpx.Client(timeout=120) as client:
            resp = client.post(API_URL, headers=headers, json=body)
            resp.raise_for_status()

        data = resp.json()
        logger.debug("Claude response status={}", resp.status_code)

        content = data["content"][0]["text"]
        usage = data["usage"]

        return LLMResponse(
            content=content,
            usage=TokenUsage(
                prompt_tokens=usage["input_tokens"],
                completion_tokens=usage["output_tokens"],
            ),
            model=self.model,
            provider=self.name,
        )
