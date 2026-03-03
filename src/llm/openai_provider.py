from __future__ import annotations

from typing import Any

import httpx
from loguru import logger

from src.llm.provider import LLMResponse, Message, TokenUsage

API_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"


class OpenAIProvider:
    """OpenAI Chat Completion provider via httpx (no SDK)."""

    name: str = "openai"

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL) -> None:
        self.model = model
        self._api_key = api_key

    def complete(self, messages: list[Message], **kwargs: Any) -> LLMResponse:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            **kwargs,
        }

        with httpx.Client(timeout=120) as client:
            resp = client.post(API_URL, headers=headers, json=body)
            resp.raise_for_status()

        data = resp.json()
        logger.debug("OpenAI response status={}", resp.status_code)

        content = data["choices"][0]["message"]["content"]
        usage = data["usage"]

        return LLMResponse(
            content=content,
            usage=TokenUsage(
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
            ),
            model=self.model,
            provider=self.name,
        )
