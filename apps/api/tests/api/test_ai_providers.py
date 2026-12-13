"""Local credential isolation and explicit provider selection."""

import httpx
import pytest
from pydantic import SecretStr

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings


@pytest.mark.anyio
async def test_provider_settings_are_local_redacted_and_explicit() -> None:
    app = create_app(Settings(environment="test"))
    other_app = create_app(Settings(environment="test"))
    path = "/api/v1/settings/ai-providers"
    async with (
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=other_app), base_url="http://test"
        ) as other,
    ):
        assert (await client.get(path)).json() == []
        private_key = "private-test-value"
        response = await client.put(
            path, json={"provider": "openai", "model": "chosen-model", "api_key": private_key}
        )
        assert response.is_success
        assert response.json()[0]["default"]
        assert private_key not in response.text
        assert (await other.get(path)).json() == []
        malformed = await client.put(
            path, json={"provider": "openai", "api_key": {"value": private_key}}
        )
        assert malformed.status_code == 422
        assert private_key not in malformed.text
        assert (
            await client.get(path, headers={"Origin": "https://example.com"})
        ).status_code == 403
        ollama = await client.put(path, json={"provider": "ollama", "model": "local-model"})
        assert [p["provider"] for p in ollama.json() if p["default"]] == ["openai"]
        switched = await client.post(path + "/ollama/default")
        assert [p["provider"] for p in switched.json() if p["default"]] == ["ollama"]
        assert (await client.delete(path + "/ollama")).status_code == 204
        assert not any(p["default"] for p in (await client.get(path)).json())


@pytest.mark.anyio
async def test_probe_is_explicit_and_never_activates_a_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from text_to_sql_api.adapters.http_models import HttpModelProvider
    from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage

    async def probe(provider: HttpModelProvider, task: ModelTask) -> ModelResponse:
        assert provider.connection.model == "selected"
        assert task.task_name == "connection_test"
        assert not task.evidence.references
        return ModelResponse('{"connected":true}', ModelUsage(1, 1))

    monkeypatch.setattr(HttpModelProvider, "complete", probe)
    path = "/api/v1/settings/ai-providers"
    profile = {"provider": "ollama", "model": "selected"}
    app = create_app(Settings(environment="test"))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(path + "/test", json=profile)
        assert response.json() == {"connected": True, "input_tokens": 1, "output_tokens": 1}
        assert (await client.get(path)).json() == []
    hosted = create_app(
        Settings(
            environment="production",
            ai_provider="ollama",
            ai_model="selected",
            app_database_dsn=SecretStr("postgresql://localhost/test"),
        )
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=hosted), base_url="http://127.0.0.1"
    ) as client:
        assert (await client.post(path + "/test", json=profile)).status_code == 403
        assert (await client.put(path, json=profile)).status_code == 403


@pytest.mark.anyio
async def test_gemini_settings_probe_uses_native_json_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from text_to_sql_api.adapters.http_models import HttpModelProvider, ProviderConnection
    from text_to_sql_api.api.routes.ai_providers import LocalProviders

    def gemini(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == (
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent"
        )
        assert request.headers["x-goog-api-key"] == "test-key"
        assert "authorization" not in request.headers
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"connected":true}'}]}}],
                "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 4},
            },
        )

    def adapter(_registry: LocalProviders, connection: ProviderConnection) -> HttpModelProvider:
        return HttpModelProvider(connection, transport=httpx.MockTransport(gemini))

    monkeypatch.setattr(LocalProviders, "adapter", adapter)
    app = create_app(Settings(environment="test"))
    base = "/api/v1/settings/ai-providers"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            base + "/test",
            json={"provider": "gemini", "model": "gemini-test", "api_key": "test-key"},
        )
        assert response.json() == {"connected": True, "input_tokens": 9, "output_tokens": 4}
        assert (await client.get(base)).json() == []
