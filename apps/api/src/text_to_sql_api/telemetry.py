"""Allow-listed request telemetry, correlation, and RED metrics."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from time import monotonic_ns
from typing import Literal
from uuid import uuid4

from fastapi import Request, status
from opentelemetry import metrics, trace
from opentelemetry.metrics import Meter
from opentelemetry.trace import Tracer
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

type RequestOutcome = Literal["success", "client_error", "server_error"]

_SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}\Z")
_ALLOWED_METHODS = frozenset({"DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"})


@dataclass(frozen=True, slots=True)
class RequestTelemetry:
    """The complete allow-list for one HTTP request telemetry event."""

    request_id: str
    method: str
    route: str
    status_code: int
    outcome: RequestOutcome
    duration_ms: float


class AllowlistedTelemetry:
    """Emit one safe event to logs, OpenTelemetry spans, and RED instruments."""

    def __init__(
        self,
        *,
        service_name: str,
        logger: logging.Logger | None = None,
        tracer: Tracer | None = None,
        meter: Meter | None = None,
        event_observer: Callable[[RequestTelemetry], None] | None = None,
    ) -> None:
        self._logger = logger or logging.getLogger("text_to_sql_api.telemetry")
        self._tracer = tracer or trace.get_tracer(service_name)
        current_meter = meter or metrics.get_meter(service_name)
        self._requests = current_meter.create_counter(
            "http.server.requests",
            description="HTTP requests received",
        )
        self._errors = current_meter.create_counter(
            "http.server.request.errors",
            description="HTTP server errors",
        )
        self._duration = current_meter.create_histogram(
            "http.server.request.duration",
            unit="ms",
            description="HTTP request duration",
        )
        self._event_observer = event_observer

    @contextmanager
    def request_span(self, *, request_id: str, method: str) -> Iterator[None]:
        """Open a request span with only pre-approved initial attributes."""

        with self._tracer.start_as_current_span(
            "http.request",
            attributes={
                "request.id": request_id,
                "http.request.method": method,
            },
        ):
            yield

    def record(self, event: RequestTelemetry) -> None:
        """Record one completed request without accepting arbitrary attributes."""

        attributes: dict[str, str | int] = {
            "http.request.method": event.method,
            "http.route": event.route,
            "http.response.status_code": event.status_code,
            "request.outcome": event.outcome,
        }
        span = trace.get_current_span()
        span.set_attribute("http.route", event.route)
        span.set_attribute("http.response.status_code", event.status_code)
        span.set_attribute("request.outcome", event.outcome)
        span.set_attribute("http.request.duration_ms", event.duration_ms)
        self._requests.add(1, attributes)
        if event.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
            self._errors.add(1, attributes)
        self._duration.record(event.duration_ms, attributes)
        self._logger.info(json.dumps(asdict(event), sort_keys=True, separators=(",", ":")))
        if self._event_observer is not None:
            self._event_observer(event)


class RequestTelemetryMiddleware:
    """Correlate requests and emit one sanitized completion event."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        telemetry: AllowlistedTelemetry,
        request_id_factory: Callable[[], str] | None = None,
        clock_ns: Callable[[], int] = monotonic_ns,
    ) -> None:
        self.app = app
        self._telemetry = telemetry
        self._request_id_factory = request_id_factory or (lambda: uuid4().hex)
        self._clock_ns = clock_ns

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive=receive)
        request_id = _request_id(request.headers.get("X-Request-ID"), self._request_id_factory)
        started_ns = self._clock_ns()
        method = _method(request.method)
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        response_started = False
        recorded = False

        def record() -> None:
            nonlocal recorded
            if recorded:
                return
            recorded = True
            self._telemetry.record(
                RequestTelemetry(
                    request_id=request_id,
                    method=method,
                    route=_route_template(request),
                    status_code=status_code,
                    outcome=_outcome(status_code),
                    duration_ms=max(0.0, (self._clock_ns() - started_ns) / 1_000_000),
                )
            )

        async def send_with_telemetry(message: Message) -> None:
            nonlocal response_started, status_code
            if message["type"] == "http.response.start":
                response_started = True
                status_code = int(message["status"])
                headers = list(message.get("headers", ()))
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                record()

        with self._telemetry.request_span(request_id=request_id, method=method):
            try:
                await self.app(scope, receive, send_with_telemetry)
            except Exception:
                status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
                if response_started:
                    record()
                    raise
                response = JSONResponse(
                    status_code=status_code,
                    content={"detail": "Internal server error"},
                )
                await response(scope, receive, send_with_telemetry)
            finally:
                record()


def _request_id(value: str | None, factory: Callable[[], str]) -> str:
    if value is not None and _SAFE_REQUEST_ID.fullmatch(value) is not None:
        return value
    generated = factory()
    if _SAFE_REQUEST_ID.fullmatch(generated) is None:
        raise ValueError("Generated request identifier is invalid")
    return generated


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) and path.startswith("/") else "unmatched"


def _method(value: str) -> str:
    normalized = value.upper()
    return normalized if normalized in _ALLOWED_METHODS else "OTHER"


def _outcome(status_code: int) -> RequestOutcome:
    if status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        return "server_error"
    if status_code >= status.HTTP_400_BAD_REQUEST:
        return "client_error"
    return "success"


__all__ = ["AllowlistedTelemetry", "RequestTelemetry", "RequestTelemetryMiddleware"]
