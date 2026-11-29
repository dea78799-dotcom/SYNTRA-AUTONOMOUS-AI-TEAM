import httpx
import pytest

from syntra_team.provider import (
    AIProviderError,
    GEMINI_CHAT_COMPLETIONS_URL,
    GeminiConfig,
    GeminiProvider,
)


@pytest.mark.asyncio
async def test_gemini_provider_sends_expected_request_and_parses_text():
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = __import__("json").loads(request.content)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "Research findings"}}]
        })

    provider = GeminiProvider(
        GeminiConfig(api_key="test-secret", model="test-model"),
        transport=httpx.MockTransport(handler),
    )
    result = await provider.complete(system_prompt="system", user_prompt="task")

    assert result == "Research findings"
    assert captured["url"] == GEMINI_CHAT_COMPLETIONS_URL
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["stream"] is False


@pytest.mark.asyncio
async def test_gemini_provider_rejects_http_error_without_exposing_body():
    async def handler(request):
        return httpx.Response(401, text="test-secret invalid")

    provider = GeminiProvider(
        GeminiConfig(api_key="test-secret"),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(AIProviderError) as error:
        await provider.complete(system_prompt="system", user_prompt="task")
    assert "401" in str(error.value)
    assert "test-secret" not in str(error.value)


@pytest.mark.asyncio
async def test_gemini_provider_rejects_invalid_response():
    async def handler(request):
        return httpx.Response(200, json={"unexpected": []})

    provider = GeminiProvider(
        GeminiConfig(api_key="test-secret"),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(AIProviderError, match="invalid response"):
        await provider.complete(system_prompt="system", user_prompt="task")


def test_provider_config_rejects_missing_key_and_unsafe_limits():
    with pytest.raises(ValueError, match="API key"):
        GeminiProvider(GeminiConfig(api_key=""))
    with pytest.raises(ValueError, match="timeout"):
        GeminiProvider(GeminiConfig(api_key="x", timeout_seconds=90))
    with pytest.raises(ValueError, match="tokens"):
        GeminiProvider(GeminiConfig(api_key="x", max_output_tokens=9999))
