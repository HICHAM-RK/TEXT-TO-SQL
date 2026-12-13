"""Loopback-only AI provider controls for a single local installation."""

from collections.abc import Callable, Coroutine
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from text_to_sql_api.adapters.http_models import (
    HttpModelProvider,
    ProviderConnection,
    ProviderError,
    ProviderId,
)
from text_to_sql_api.api.local_ai import require_local_ai
from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import EvidenceBundle


class _PrivateInputRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def private_input(request: Request) -> Response:
            try:
                return await handle(request)
            except RequestValidationError:
                raise HTTPException(422, "Check the provider configuration fields.") from None

        return private_input


router = APIRouter(
    prefix="/settings/ai-providers", tags=["settings"], route_class=_PrivateInputRoute
)


class ProviderDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: ProviderId
    model: str = Field(default="", max_length=240)
    api_key: SecretStr | None = None
    local_endpoint: str | None = Field(default=None, max_length=256)


class ProviderStatus(BaseModel):
    provider: ProviderId
    model: str
    local_endpoint: str | None
    default: bool
    input_tokens: int = 0
    output_tokens: int = 0


class ConnectionProbe(BaseModel):
    connected: bool


class ConnectionTestResult(BaseModel):
    connected: bool
    input_tokens: int
    output_tokens: int


class LocalProviders:
    """Process-local provider settings and an atomic default for future calls."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.connections: dict[ProviderId, ProviderConnection] = {}
        self.default: ProviderId | None = None
        self.usage: dict[ProviderId, ModelUsage] = {}
        if (
            settings.environment != "production"
            and settings.ai_provider
            and settings.ai_model
            and (settings.ai_provider == "ollama" or settings.ai_api_key)
        ):
            self.connections[settings.ai_provider] = ProviderConnection(
                settings.ai_provider,
                settings.ai_model,
                settings.ai_api_key,
                settings.ai_ollama_endpoint,
            )
            self.default = settings.ai_provider

    def adapter(self, connection: ProviderConnection) -> HttpModelProvider:
        return HttpModelProvider(
            connection,
            timeout=self.settings.ai_timeout_seconds,
            max_tokens=self.settings.ai_max_output_tokens,
            connect_retries=self.settings.ai_connect_retries,
        )

    def draft(self, command: ProviderDraft) -> ProviderConnection:
        previous = self.connections.get(command.provider)
        key = command.api_key or (previous.api_key if previous else None)
        if command.provider != "ollama" and (key is None or not key.get_secret_value().strip()):
            raise ProviderError("Enter an API key for this provider.")
        connection = ProviderConnection(
            command.provider,
            command.model.strip(),
            key if command.provider != "ollama" else None,
            command.local_endpoint,
        )
        connection.endpoint()
        return connection

    def status(self) -> list[ProviderStatus]:
        return [
            ProviderStatus(
                provider=c.provider,
                model=c.model,
                local_endpoint=c.local_endpoint,
                default=c.provider == self.default,
                input_tokens=self.usage.get(c.provider, ModelUsage(0, 0)).input_tokens,
                output_tokens=self.usage.get(c.provider, ModelUsage(0, 0)).output_tokens,
            )
            for c in self.connections.values()
        ]

    async def complete(self, task: ModelTask) -> ModelResponse:
        if self.default is None:
            raise ProviderError("Connect an AI provider to start analyzing your data.")
        connection = self.connections[self.default]
        result = await self.adapter(connection).complete(task)
        if self.connections.get(connection.provider) is connection:
            previous = self.usage.get(connection.provider, ModelUsage(0, 0))
            self.usage[connection.provider] = ModelUsage(
                previous.input_tokens + result.usage.input_tokens,
                previous.output_tokens + result.usage.output_tokens,
            )
        return result


def _local(request: Request) -> LocalProviders:
    registry = cast(LocalProviders, request.app.state.ai_providers)
    require_local_ai(request, registry.settings)
    return registry


@router.get("")
async def providers(request: Request) -> list[ProviderStatus]:
    return _local(request).status()


@router.put("")
async def save(command: ProviderDraft, request: Request) -> list[ProviderStatus]:
    registry = _local(request)
    try:
        connection = registry.draft(command)
        connection.selected_model()
    except ProviderError as error:
        raise HTTPException(422, str(error)) from None
    registry.connections[connection.provider] = connection
    if registry.default is None:
        registry.default = connection.provider
    return registry.status()


@router.post("/models")
async def models(command: ProviderDraft, request: Request) -> tuple[str, ...]:
    registry = _local(request)
    try:
        connection = (
            ProviderConnection("openrouter", "", local_endpoint=command.local_endpoint)
            if command.provider == "openrouter"
            else registry.draft(command)
        )
        return await registry.adapter(connection).list_models()
    except ProviderError as error:
        raise HTTPException(502, str(error)) from None


@router.post("/test")
async def test_connection(command: ProviderDraft, request: Request) -> ConnectionTestResult:
    registry = _local(request)
    try:
        adapter = registry.adapter(registry.draft(command))
        result = await adapter.complete(
            ModelTask(
                "connection_test",
                "Reply with connected true.",
                EvidenceBundle("probe", "local", ()),
                "Structured boolean",
                ConnectionProbe,
            )
        )
        probe = ConnectionProbe.model_validate_json(result.content)
        if not probe.connected:
            raise ProviderError("The model failed the structured output check.")
        return ConnectionTestResult(
            connected=probe.connected,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
        )
    except ProviderError as error:
        raise HTTPException(502, str(error)) from None


@router.post("/{provider}/default")
async def set_default(provider: ProviderId, request: Request) -> list[ProviderStatus]:
    registry = _local(request)
    if provider not in registry.connections:
        raise HTTPException(404, "Configure this provider first.")
    registry.default = provider
    return registry.status()


@router.delete("/{provider}", status_code=204)
async def disconnect(provider: ProviderId, request: Request) -> Response:
    registry = _local(request)
    registry.connections.pop(provider, None)
    registry.usage.pop(provider, None)
    if registry.default == provider:
        registry.default = None
    return Response(status_code=204)
