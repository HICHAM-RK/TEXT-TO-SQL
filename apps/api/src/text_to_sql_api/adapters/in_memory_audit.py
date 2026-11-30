"""Process-local append-only audit store for the initial vertical slice."""

from __future__ import annotations

from text_to_sql_api.domain import AuditEvent, AuditTrail


class InMemoryAuditStore:
    """Retain typed audit streams without accepting arbitrary payloads."""

    def __init__(self) -> None:
        self._trails: dict[tuple[str, str], AuditTrail] = {}

    async def append(self, event: AuditEvent) -> None:
        key = (event.workspace_id, event.session_id)
        trail = self._trails.get(key)
        if trail is None:
            trail = AuditTrail.empty(
                session_id=event.session_id,
                workspace_id=event.workspace_id,
            )
        self._trails[key] = trail.append(event)

    async def read(self, *, workspace_id: str, session_id: str) -> AuditTrail:
        return self._trails.get(
            (workspace_id, session_id),
            AuditTrail.empty(session_id=session_id, workspace_id=workspace_id),
        )


__all__ = ["InMemoryAuditStore"]
