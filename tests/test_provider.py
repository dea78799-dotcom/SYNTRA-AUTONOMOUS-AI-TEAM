import asyncio
import json

import httpx2 as httpx
import pytest

from syntra_team.provider import (
    AIProviderError,
    GEMINI_CHAT_COMPLETIONS_URL,
    GeminiConfig,
    GeminiProvider,
)


def test_gemini_provider_sends_expected_request_and_parses_text():
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers["Authorization"]
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "Research findings"}}]
        })

    async def scenario():
        provider = GeminiProvider(
            GeminiConfig(api_key="test-secret", model="test-model"),
            transport=httpx.MockTransport(handler),
        )
        return await provider.complete(system_prompt="system", user_prompt="task")

    result = asyncio.run(scenario())
    assert result == "Research findings"
    assert captured["url"] == GEMINI_CHAT_COMPLETIONS_URL
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["stream"] is False


def test_gemini_provider_rejects_http_error_without_exposing_body():
    async def handler(request):
        return httpx.Response(401, text="test-secret invalid")

    async def scenario():
        provider = GeminiProvider(
            GeminiConfig(api_key="test-secret"),
            transport=httpx.MockTransport(handler),
        )
        with pytest.raises(AIProviderError) as error:
            await provider.complete(system_prompt="system", user_prompt="task")
        assert "401" in str(error.value)
        assert "test-secret" not in str(error.value)

    asyncio.run(scenario())


def test_gemini_provider_rejects_invalid_response():
    async def handler(request):
        return httpx.Response(200, json={"unexpected": []})

    async def scenario():
        provider = GeminiProvider(
            GeminiConfig(api_key="test-secret"),
            transport=httpx.MockTransport(handler),
        )
        with pytest.raises(AIProviderError, match="invalid response"):
            await provider.complete(system_prompt="system", user_prompt="task")

    asyncio.run(scenario())


def test_provider_config_rejects_missing_key_and_unsafe_limits():
    with pytest.raises(ValueError, match="API key"):
        GeminiProvider(GeminiConfig(api_key=""))
    with pytest.raises(ValueError, match="timeout"):
        GeminiProvider(GeminiConfig(api_key="x", timeout_seconds=90))
    with pytest.raises(ValueError, match="tokens"):
        GeminiProvider(GeminiConfig(api_key="x", max_output_tokens=9999))


def test_team_service_can_run_nine_mocked_specialists(monkeypatch):
    from syntra_team import agents

    class FakeProvider:
        def __init__(self):
            self.calls = 0

        async def complete(self, *, system_prompt, user_prompt):
            self.calls += 1
            return f"Mock report {self.calls}"

    fake = FakeProvider()
    monkeypatch.setattr(agents.settings, "ai_mode", "gemini")
    service = agents.TeamService(provider=fake)

    async def scenario():
        plan = await service.make_plan("Review SYNTRA safely", None)
        reports = await service.run_team(plan.tasks)
        return reports

    reports = asyncio.run(scenario())
    assert len(reports) == 9
    assert fake.calls == 9
    assert all(report.requires_human_approval for report in reports)
    assert reports[0].findings == "Mock report 1"
