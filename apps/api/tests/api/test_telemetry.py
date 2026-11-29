"""HTTP telemetry redaction and RED-metric contracts."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict

import httpx
import pytest
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from starlette.types import Message, Receive, Scope, Send

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings
from text_to_sql_api.telemetry import (
    AllowlistedTelemetry,
    RequestTelemetry,
    RequestTelemetryMiddleware,
)


@pytest.mark.anyio
async def test_http_telemetry_is_allowlisted_correlated_and_records_red_metrics(
    caplog: pytest.LogCaptureFixture,
) -> None:
    events: list[RequestTelemetry] = []
    metric_reader = InMemoryMetricReader()
    meter_provider = MeterProvider(metric_readers=[metric_reader])
    telemetry = AllowlistedTelemetry(
        service_name="text-to-sql-test",
        logger=logging.getLogger("text_to_sql_api.telemetry.test"),
        tracer=TracerProvider().get_tracer("text-to-sql-test"),
        meter=meter_provider.get_meter("text-to-sql-test"),
        event_observer=events.append,
    )
    app = create_app(Settings(environment="test"), telemetry=telemetry)

    @app.get("/api/v1/telemetry-test-failure")
    async def telemetry_test_failure() -> None:
        raise RuntimeError("PRIVATE-EXCEPTION-SENTINEL")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    caplog.set_level(logging.INFO, logger="text_to_sql_api.telemetry.test")
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/telemetry-test-failure",
            params={"question": "PRIVATE-QUESTION-SENTINEL"},
            headers={
                "Authorization": "Bearer PRIVATE-CREDENTIAL-SENTINEL",
                "X-Request-ID": "request-safe-123",
            },
        )

    assert response.status_code == 500
    assert response.headers["x-request-id"] == "request-safe-123"
    assert len(events) == 1
    event = events[0]
    assert asdict(event) == {
        "request_id": "request-safe-123",
        "method": "GET",
        "route": "/api/v1/telemetry-test-failure",
        "status_code": 500,
        "outcome": "server_error",
        "duration_ms": event.duration_ms,
    }
    assert event.duration_ms >= 0
    emitted = caplog.text
    assert "PRIVATE-EXCEPTION-SENTINEL" not in emitted
    assert "PRIVATE-QUESTION-SENTINEL" not in emitted
    assert "PRIVATE-CREDENTIAL-SENTINEL" not in emitted
    metrics = metric_reader.get_metrics_data()
    assert metrics is not None
    metric_names = {
        metric.name
        for resource_metrics in metrics.resource_metrics
        for scope_metrics in resource_metrics.scope_metrics
        for metric in scope_metrics.metrics
    }
    assert metric_names == {
        "http.server.request.duration",
        "http.server.request.errors",
        "http.server.requests",
    }


@pytest.mark.anyio
async def test_invalid_request_id_is_replaced_without_echoing_untrusted_text() -> None:
    events: list[RequestTelemetry] = []
    telemetry = AllowlistedTelemetry(
        service_name="text-to-sql-test",
        event_observer=events.append,
    )
    app = create_app(Settings(environment="test"), telemetry=telemetry)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/health",
            headers={"X-Request-ID": "PRIVATE INVALID REQUEST ID"},
        )

    request_id = response.headers["x-request-id"]
    assert response.status_code == 200
    assert request_id != "PRIVATE INVALID REQUEST ID"
    assert len(request_id) == 32
    assert events[0].request_id == request_id


@pytest.mark.anyio
async def test_streaming_request_is_recorded_only_after_the_final_body() -> None:
    events: list[RequestTelemetry] = []
    release = asyncio.Event()

    async def streaming_app(scope: Scope, receive: Receive, send: Send) -> None:
        del scope, receive
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"first", "more_body": True})
        await release.wait()
        await send({"type": "http.response.body", "body": b"last", "more_body": False})

    middleware = RequestTelemetryMiddleware(
        streaming_app,
        telemetry=AllowlistedTelemetry(
            service_name="text-to-sql-test",
            event_observer=events.append,
        ),
    )
    sent: list[Message] = []

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    task = asyncio.create_task(
        middleware(
            {
                "type": "http",
                "http_version": "1.1",
                "asgi": {"version": "3.0"},
                "method": "GET",
                "scheme": "http",
                "path": "/stream",
                "raw_path": b"/stream",
                "query_string": b"",
                "headers": [],
                "server": ("test", 80),
                "client": ("test", 123),
                "root_path": "",
            },
            receive,
            send,
        )
    )
    await asyncio.sleep(0)
    assert events == []
    release.set()
    await task
    assert len(sent) == 3
    assert len(events) == 1
