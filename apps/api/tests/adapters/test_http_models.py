"""Offline provider payload and structured response contracts."""

import json
from typing import Any, get_args

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from text_to_sql_api.adapters.http_models import (
    BASE_URLS,
    HttpModelProvider,
    ProviderConnection,
    ProviderError,
    ProviderId,
)
from text_to_sql_api.application.contracts import ModelTask, ModelUsage
from text_to_sql_api.domain import EvidenceBundle


class Answer(BaseModel):
    answer: str


@pytest.mark.anyio
@pytest.mark.parametrize("provider", get_args(ProviderId.__value__))
async def test_provider_discovery_and_structured_completion(provider: ProviderId) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if provider == "gemini" and request.method == "GET":
            assert request.url.path == "/v1beta/models"
            assert request.headers["x-goog-api-key"] == "test-key"
            assert "authorization" not in request.headers
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "models/model-a",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                        {
                            "name": "models/embedding-only",
                            "supportedGenerationMethods": ["embedContent"],
                        },
                    ]
                },
            )
        assert str(request.url).startswith(BASE_URLS[provider] + "/")
        if provider == "gemini":
            assert request.headers["x-goog-api-key"] == "test-key"
        elif provider == "anthropic":
            assert request.headers["x-api-key"] == "test-key"
        elif provider != "ollama" and not (provider == "openrouter" and request.method == "GET"):
            assert request.headers["authorization"] == "Bearer test-key"
        payload: dict[str, Any]
        if request.method == "GET":
            payload = (
                {"models": [{"name": "model-a"}]}
                if provider == "ollama"
                else {
                    "data": [{"id": "vendor/model-a", "supported_parameters": ["response_format"]}]
                }
                if provider == "openrouter"
                else {"data": [{"id": "model-a"}]}
            )
        else:
            body = json.loads(request.content)
            if provider != "gemini":
                assert body["model"] == model
            if provider == "anthropic":
                assert request.url.path.endswith("/messages")
                assert body["tool_choice"]["name"] == "submit"
                payload = {
                    "content": [{"type": "tool_use", "name": "submit", "input": {"answer": "ok"}}],
                    "usage": {"input_tokens": 2, "output_tokens": 3},
                }
            elif provider == "ollama":
                assert request.url.path == "/api/chat"
                assert body["format"]["type"] == "object"
                payload = {
                    "message": {"content": '{"answer":"ok"}'},
                    "prompt_eval_count": 2,
                    "eval_count": 3,
                }
            elif provider == "gemini":
                assert request.url.path == f"/v1beta/models/{model}:generateContent"
                assert request.url.query == b""
                assert "authorization" not in request.headers
                assert body["generationConfig"]["responseMimeType"] == "application/json"
                payload = {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"thought": True, "text": "Hidden reasoning"},
                                    {"text": '{"answer":"ok"}'},
                                ]
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 2,
                        "candidatesTokenCount": 2,
                        "thoughtsTokenCount": 1,
                    },
                }
            else:
                assert request.url.path.endswith("/chat/completions")
                assert body["response_format"]["type"] == "json_object"
                payload = {
                    "choices": [{"message": {"content": '{"answer":"ok"}'}}],
                    "usage": {"prompt_tokens": 2, "completion_tokens": 3},
                }
        return httpx.Response(200, json=payload)

    model = "vendor/model-a" if provider == "openrouter" else "model-a"
    configured_model = f"models/{model}" if provider == "gemini" else model
    adapter = HttpModelProvider(
        ProviderConnection(provider, configured_model, SecretStr("test-key")),
        transport=httpx.MockTransport(respond),
    )
    assert await adapter.list_models() == (model,)
    result = await adapter.complete(
        ModelTask("probe", "Reply ok", EvidenceBundle("probe", "test", ()), "JSON", Answer)
    )
    assert json.loads(result.content) == {"answer": "ok"}
    assert result.usage == ModelUsage(2, 3)


@pytest.mark.anyio
async def test_errors_are_sanitized_and_ollama_is_loopback_only() -> None:
    adapter = HttpModelProvider(
        ProviderConnection("openai", "model-a", SecretStr("test-key")),
        transport=httpx.MockTransport(lambda _: httpx.Response(401, text="private-key echo")),
    )
    with pytest.raises(ProviderError, match="rejected the API key") as error:
        await adapter.list_models()
    assert "private-key" not in str(error.value)
    with pytest.raises(ProviderError, match="loopback"):
        ProviderConnection("ollama", "model-a", local_endpoint="https://example.com").endpoint()


@pytest.mark.anyio
async def test_invalid_structured_response_is_rejected() -> None:
    adapter = HttpModelProvider(
        ProviderConnection("ollama", "model-a"),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"message": {"content": '{"wrong":"value"}'}})
        ),
    )
    task = ModelTask("probe", "Reply ok", EvidenceBundle("probe", "test", ()), "JSON", Answer)
    with pytest.raises(ProviderError, match="valid structured output"):
        await adapter.complete(task)


@pytest.mark.anyio
async def test_connect_retry_stays_on_requested_provider() -> None:
    attempts = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert request.url.host == "api.deepseek.com"
        if attempts == 1:
            raise httpx.ConnectError("unavailable", request=request)
        return httpx.Response(200, json={"data": [{"id": "test-model"}]})

    adapter = HttpModelProvider(
        ProviderConnection("deepseek", "", SecretStr("test-key")),
        transport=httpx.MockTransport(respond),
        connect_retries=1,
    )
    assert await adapter.list_models() == ("test-model",)
    assert attempts == 2


@pytest.mark.anyio
async def test_openrouter_discovery_filters_capabilities_and_disallows_automatic_routing() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert "authorization" not in request.headers
        assert request.url.params["supported_parameters"] == "response_format"
        assert request.url.params["output_modalities"] == "text"
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "vendor/chat", "supported_parameters": ["response_format"]},
                    {"id": "vendor/no-json", "supported_parameters": []},
                    {"id": "openrouter/auto", "supported_parameters": ["response_format"]},
                ]
            },
        )

    adapter = HttpModelProvider(
        ProviderConnection("openrouter", "openrouter/auto", SecretStr("ignored-discovery-key")),
        transport=httpx.MockTransport(respond),
    )
    assert await adapter.list_models() == ("vendor/chat",)
    task = ModelTask("probe", "Reply ok", EvidenceBundle("probe", "test", ()), "JSON", Answer)
    with pytest.raises(ProviderError, match="specific OpenRouter model"):
        await adapter.complete(task)


@pytest.mark.anyio
async def test_gemini_discovery_follows_opaque_cursors_and_filters_generation() -> None:
    requested: list[str | None] = []

    def respond(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("pageToken")
        requested.append(cursor)
        assert request.url.path == "/v1beta/models"
        assert request.url.params["pageSize"] == "1000"
        assert request.headers["x-goog-api-key"] == "test-key"
        assert "test-key" not in str(request.url)
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "models/chat-a", "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/embeddings", "supportedGenerationMethods": ["embedContent"]},
                ]
                if cursor is None
                else [
                    {"name": "models/chat-b", "supportedGenerationMethods": ["generateContent"]},
                ],
                **({"nextPageToken": "opaque+&token"} if cursor is None else {}),
            },
        )

    adapter = HttpModelProvider(
        ProviderConnection("gemini", "", SecretStr("test-key")),
        transport=httpx.MockTransport(respond),
    )
    assert await adapter.list_models() == ("chat-a", "chat-b")
    assert requested == [None, "opaque+&token"]


@pytest.mark.anyio
async def test_anthropic_discovery_uses_last_id_without_dropping_later_models() -> None:
    pages: list[str | None] = []

    def respond(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("after_id")
        pages.append(cursor)
        assert request.url.path == "/v1/models"
        assert request.headers["x-api-key"] == "test-key"
        assert request.url.params["limit"] == "100"
        if cursor is None:
            return httpx.Response(
                200,
                json={
                    "data": [{"id": "claude-a"}],
                    "last_id": "claude-a",
                    "has_more": True,
                },
            )
        return httpx.Response(
            200,
            json={
                "data": [{"id": "claude-b"}],
                "last_id": "claude-b",
                "has_more": False,
            },
        )

    adapter = HttpModelProvider(
        ProviderConnection("anthropic", "", SecretStr("test-key")),
        transport=httpx.MockTransport(respond),
    )
    assert await adapter.list_models() == ("claude-a", "claude-b")
    assert pages == [None, "claude-a"]


@pytest.mark.anyio
async def test_anthropic_discovery_fails_closed_when_cursor_repeats() -> None:
    adapter = HttpModelProvider(
        ProviderConnection("anthropic", "", SecretStr("test-key")),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={
                    "data": [{"id": "claude-a"}],
                    "last_id": "claude-a",
                    "has_more": True,
                },
            )
        ),
    )
    with pytest.raises(ProviderError, match="invalid model listing cursor"):
        await adapter.list_models()


@pytest.mark.anyio
async def test_gemini_invalid_key_error_is_specific_and_redacted() -> None:
    adapter = HttpModelProvider(
        ProviderConnection("gemini", "", SecretStr("test-key")),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                400,
                json={
                    "error": {
                        "message": "private provider detail",
                        "details": [{"reason": "API_KEY_INVALID"}],
                    },
                },
            )
        ),
    )
    with pytest.raises(ProviderError, match="Gemini rejected the API key") as error:
        await adapter.list_models()
    assert "private provider detail" not in str(error.value)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("response", "message"),
    [
        ({"candidates": [{"finishReason": "MAX_TOKENS"}]}, "output token limit"),
        ({"promptFeedback": {"blockReason": "SAFETY"}}, "blocked the request"),
    ],
)
async def test_gemini_reports_why_no_structured_result_was_returned(
    response: dict[str, Any], message: str
) -> None:
    adapter = HttpModelProvider(
        ProviderConnection("gemini", "gemini-test", SecretStr("test-key")),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response)),
    )
    task = ModelTask("probe", "Reply ok", EvidenceBundle("probe", "test", ()), "JSON", Answer)
    with pytest.raises(ProviderError, match=message):
        await adapter.complete(task)
