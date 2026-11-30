"""Process-local ordered progress-event storage."""

from __future__ import annotations

import asyncio

from text_to_sql_api.application.contracts import (
    MAX_PROGRESS_EVENTS,
    ProgressEvent,
    ProgressEventDraft,
)


class InMemoryProgressEventStore:
    """Assign monotonic event IDs and replay one workspace/session stream."""

    def __init__(self) -> None:
        self._events: list[ProgressEvent] = []
        self._next_event_id = 1
        self._lock = asyncio.Lock()

    async def append(self, draft: ProgressEventDraft) -> ProgressEvent:
        """Append one safe event with a monotonic identifier."""

        async with self._lock:
            event = ProgressEvent(
                event_id=self._next_event_id,
                workspace_id=draft.workspace_id,
                session_id=draft.session_id,
                stage=draft.stage,
                status=draft.status,
                display_message=draft.display_message,
                occurred_at=draft.occurred_at,
                artifact_reference=draft.artifact_reference,
            )
            self._next_event_id += 1
            self._events.append(event)
            return event

    async def read_after(
        self,
        *,
        workspace_id: str,
        session_id: str,
        after_event_id: int | None,
        limit: int,
    ) -> tuple[ProgressEvent, ...]:
        """Replay a bounded ordered suffix without crossing workspace boundaries."""

        if limit <= 0 or limit > MAX_PROGRESS_EVENTS:
            raise ValueError(f"Progress event limit must be between 1 and {MAX_PROGRESS_EVENTS}")
        cursor = after_event_id or 0
        if cursor < 0:
            raise ValueError("Progress event cursor must not be negative")
        async with self._lock:
            return tuple(
                event
                for event in self._events
                if event.workspace_id == workspace_id
                and event.session_id == session_id
                and event.event_id > cursor
            )[:limit]


__all__ = ["InMemoryProgressEventStore"]
