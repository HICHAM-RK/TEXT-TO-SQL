"""Disconnect and replay coverage for query-session progress SSE."""

from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from starlette.requests import Request
from starlette.responses import StreamingResponse

from text_to_sql_api.api.routes.reviewed_queries import stream_reviewed_query_events
from text_to_sql_api.application.contracts import ProgressEvent, ProgressStage, ProgressStatus


class ProgressServiceFake:
    """Expose a fixed workspace-scoped event stream to the SSE route."""

    def __init__(self, events: tuple[ProgressEvent, ...]) -> None:
        self.events = events
        self.cursors: list[int | None] = []

    async def progress_after(
        self,
        *,
        session_id: str,
        workspace_id: str,
        after_event_id: int | None,
    ) -> tuple[ProgressEvent, ...]:
        assert session_id == "session-1"
        assert workspace_id == "workspace-1"
        self.cursors.append(after_event_id)
        cursor = after_event_id or 0
        return tuple(event for event in self.events if event.event_id > cursor)


def _disconnecting_request(app: FastAPI) -> Request:
    async def receive() -> dict[str, str]:
        return {"type": "http.disconnect"}

    return Request(
        {
            "type": "http",
            "app": app,
            "method": "GET",
            "path": "/api/v1/query-sessions/session-1/events",
            "headers": [],
            "query_string": b"",
            "scheme": "http",
            "server": ("test", 80),
            "client": ("test", 123),
        },
        receive=receive,
    )


async def _body_text(response: StreamingResponse) -> str:
    chunks: list[str] = []
    async for chunk in response.body_iterator:
        chunks.append(chunk if isinstance(chunk, str) else bytes(chunk).decode())
    return "".join(chunks)


@pytest.mark.anyio
async def test_disconnected_client_resumes_after_last_seen_event_without_duplicates() -> None:
    occurred_at = datetime(2026, 11, 29, 12, tzinfo=UTC)
    service = ProgressServiceFake(
        (
            ProgressEvent(
                event_id=1,
                workspace_id="workspace-1",
                session_id="session-1",
                stage=ProgressStage.UNDERSTAND,
                status=ProgressStatus.COMPLETED,
                display_message="Question understood",
                occurred_at=occurred_at,
            ),
            ProgressEvent(
                event_id=2,
                workspace_id="workspace-1",
                session_id="session-1",
                stage=ProgressStage.VALIDATE,
                status=ProgressStatus.COMPLETED,
                display_message="Candidate validated",
                occurred_at=occurred_at,
            ),
        )
    )
    app = FastAPI()
    app.state.reviewed_query_service = service

    initial = await stream_reviewed_query_events(
        session_id="session-1",
        workspace_id="workspace-1",
        request=_disconnecting_request(app),
        last_event_id=None,
        follow=True,
    )
    initial_body = await _body_text(initial)

    resumed = await stream_reviewed_query_events(
        session_id="session-1",
        workspace_id="workspace-1",
        request=_disconnecting_request(app),
        last_event_id="1",
        follow=True,
    )
    resumed_body = await _body_text(resumed)

    assert service.cursors == [None, 1]
    assert "id: 1\n" in initial_body
    assert "id: 2\n" in initial_body
    assert "id: 1\n" not in resumed_body
    assert "id: 2\n" in resumed_body
    assert "heartbeat" not in resumed_body
    assert "rows" not in resumed_body
