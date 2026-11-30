"""PostgreSQL ordered progress-event storage for resumable SSE."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, cast

from text_to_sql_api.application.contracts import (
    MAX_PROGRESS_EVENTS,
    ProgressEvent,
    ProgressEventDraft,
    ProgressStage,
    ProgressStatus,
)


class AsyncProgressCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...

    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncProgressConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncProgressCursor: ...


type ProgressConnectionFactory = Callable[[], AbstractAsyncContextManager[AsyncProgressConnection]]

_INSERT_SQL = """
INSERT INTO app_metadata.progress_events (
    workspace_id, session_id, stage, status, display_message,
    artifact_reference, occurred_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s)
RETURNING event_id, workspace_id, session_id, stage, status,
          display_message, occurred_at, artifact_reference
"""
_READ_SQL = """
SELECT event_id, workspace_id, session_id, stage, status,
       display_message, occurred_at, artifact_reference
FROM app_metadata.progress_events
WHERE workspace_id = %s AND session_id = %s AND event_id > %s
ORDER BY event_id
LIMIT %s
"""


class PostgresProgressEventStore:
    """Persist and replay ordered progress without private workflow payloads."""

    def __init__(self, *, connection_factory: ProgressConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def append(self, draft: ProgressEventDraft) -> ProgressEvent:
        """Append one progress event and return its database order identifier."""

        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _INSERT_SQL,
                (
                    draft.workspace_id,
                    draft.session_id,
                    draft.stage.value,
                    draft.status.value,
                    draft.display_message,
                    draft.artifact_reference,
                    draft.occurred_at,
                ),
            )
            row = await cursor.fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL progress append returned no event")
        return _event_from_row(row)

    async def read_after(
        self,
        *,
        workspace_id: str,
        session_id: str,
        after_event_id: int | None,
        limit: int,
    ) -> tuple[ProgressEvent, ...]:
        """Read a bounded ordered suffix for one workspace/session."""

        if limit <= 0 or limit > MAX_PROGRESS_EVENTS:
            raise ValueError(f"Progress event limit must be between 1 and {MAX_PROGRESS_EVENTS}")
        cursor_id = after_event_id or 0
        if cursor_id < 0:
            raise ValueError("Progress event cursor must not be negative")
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _READ_SQL,
                (workspace_id, session_id, cursor_id, limit),
            )
            rows = await cursor.fetchall()
        return tuple(_event_from_row(row) for row in rows)


def _event_from_row(row: tuple[object, ...]) -> ProgressEvent:
    if len(row) != 8:
        raise RuntimeError("PostgreSQL progress store returned an invalid row")
    (
        event_id,
        workspace_id,
        session_id,
        stage,
        status,
        display_message,
        occurred_at,
        artifact_reference,
    ) = row
    required_strings = (workspace_id, session_id, stage, status, display_message)
    if (
        not isinstance(event_id, int)
        or isinstance(event_id, bool)
        or not all(isinstance(value, str) for value in required_strings)
        or not isinstance(occurred_at, datetime)
        or (artifact_reference is not None and not isinstance(artifact_reference, str))
    ):
        raise RuntimeError("PostgreSQL progress store returned an invalid row")
    return ProgressEvent(
        event_id=event_id,
        workspace_id=cast(str, workspace_id),
        session_id=cast(str, session_id),
        stage=ProgressStage(cast(str, stage)),
        status=ProgressStatus(cast(str, status)),
        display_message=cast(str, display_message),
        occurred_at=occurred_at,
        artifact_reference=artifact_reference,
    )


__all__ = ["PostgresProgressEventStore", "ProgressConnectionFactory"]
