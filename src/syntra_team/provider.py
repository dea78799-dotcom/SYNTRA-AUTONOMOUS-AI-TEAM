"""Optional Gemini provider adapter. Network calls are disabled in free_rules mode."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx2 as httpx


GEMINI_CHAT_COMPLETIONS_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
)


class AIProviderError(RuntimeError):
    """Safe, user-facing provider error that never includes credentials or response bodies."""


class AIProvider(Protocol):
    async def complete(self, *, system_prompt: str, user_prompt: str) -> str: ...


@dataclass(frozen=True)
class GeminiConfig:
    api_key: str
    model: str = "gemini-3.8-flash"
    timeout_seconds: float = 20.0
    max_output_tokens: int = 512


class GeminiProvider:
    """Gemini through Google's documented OpenAI-compatible chat completions API."""

    def __init__(self, config: GeminiConfig, transport: httpx.AsyncBaseTransport | None = None):
        if not config.api_key.strip():
            raise ValueError("Gemini API key is required when Gemini mode is enabled.")
        if not 1 <= config.timeout_seconds <= 60:
            raise ValueError("Provider timeout must be between 1 and 60 seconds.")
        if not 64 <= config.max_output_tokens <= 2048:
            raise ValueError("Maximum output tokens must be between 64 and 2048.")
        self._config = config
        self._transport = transport

    async def complete(self, *, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": self._config.max_output_tokens,
            "stream": False,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._config.timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    GEMINI_CHAT_COMPLETIONS_URL,
                    headers={
                        "Authorization": f"Bearer {self._config.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            if response.status_code >= 400:
                raise AIProviderError(
                    f"Gemini provider returned HTTP {response.status_code}; check provider configuration and usage limits."
                )
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "\n".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            if not isinstance(content, str) or not content.strip():
                raise AIProviderError("Gemini provider returned an empty or unsupported response.")
            return content.strip()[:12000]
        except AIProviderError:
            raise
        except (httpx.TimeoutException, httpx.TransportError):
            raise AIProviderError("Gemini provider request failed or timed out; no automatic retry was attempted.") from None
        except (KeyError, IndexError, TypeError, ValueError):
            raise AIProviderError("Gemini provider returned an invalid response format.") from None
