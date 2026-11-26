"""Process-local append-only audit store for the initial vertical slice."""

from __future__ import annotations

from text_to_sql_api.domain import AuditEvent, AuditTrail


class InMemoryAuditStore:
    """Retain typed audit streams without accepting arbitrary payloads."""

    def __init__(self) -> None:
        self._trails: dict[str, AuditTrail] = {}

    async def append(self, event: AuditEvent) -> None:
        trail = self._trails.get(event.session_id)
        if trail is None:
            trail = AuditTrail.empty(session_id=event.session_id)
        self._trails[event.session_id] = trail.append(event)

    async def read(self, session_id: str) -> AuditTrail:
        return self._trails.get(session_id, AuditTrail.empty(session_id=session_id))


__all__ = ["InMemoryAuditStore"]
