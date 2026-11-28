"""PostgreSQL append-only storage for privacy-shaped audit events."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, cast

from text_to_sql_api.domain import (
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    AuditTrail,
    DuplicateAuditEventError,
    OutOfOrderAuditEventError,
)

type AuditConnectionFactory = Callable[[], AbstractAsyncContextManager["AsyncAuditConnection"]]


class AsyncAuditCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...

    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncAuditConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncAuditCursor: ...


_LOCK_SQL = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
_DUPLICATE_SQL = "SELECT event_id FROM app_metadata.audit_events WHERE event_id = %s"
_LATEST_SQL = """
SELECT occurred_at
FROM app_metadata.audit_events
WHERE workspace_id = %s AND session_id = %s
ORDER BY occurred_at DESC, event_id DESC
LIMIT 1
"""
_INSERT_SQL = """
INSERT INTO app_metadata.audit_events (
    event_id, session_id, workspace_id, actor_type, kind, occurred_at, source_id,
    candidate_fingerprint, catalog_version, semantic_version, policy_version,
    execution_id, status
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""
_READ_SQL = """
SELECT event_id, session_id, workspace_id, actor_type, kind, occurred_at, source_id,
       candidate_fingerprint, catalog_version, semantic_version, policy_version,
       execution_id, status
FROM app_metadata.audit_events
WHERE workspace_id = %s AND session_id = %s
ORDER BY occurred_at, event_id
"""


class PostgresAuditStore:
    """Append and reconstruct workspace-scoped audit trails transactionally."""

    def __init__(self, *, connection_factory: AuditConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def append(self, event: AuditEvent) -> None:
        """Append one unique, chronologically ordered event."""

        async with self._connection_factory() as connection:
            await connection.execute(_LOCK_SQL, (f"event:{event.event_id}",))
            await connection.execute(
                _LOCK_SQL,
                (f"trail:{event.workspace_id}:{event.session_id}",),
            )
            duplicate_cursor = await connection.execute(_DUPLICATE_SQL, (event.event_id,))
            if await duplicate_cursor.fetchone() is not None:
                raise DuplicateAuditEventError(f"Duplicate Audit Event: {event.event_id}")
            latest_cursor = await connection.execute(
                _LATEST_SQL,
                (event.workspace_id, event.session_id),
            )
            latest_row = await latest_cursor.fetchone()
            if latest_row is not None:
                latest_at = latest_row[0]
                if not isinstance(latest_at, datetime):
                    raise RuntimeError("PostgreSQL audit store returned an invalid timestamp")
                if event.occurred_at < latest_at:
                    raise OutOfOrderAuditEventError("Audit Events must be appended in time order")
            await connection.execute(
                _INSERT_SQL,
                (
                    event.event_id,
                    event.session_id,
                    event.workspace_id,
                    event.actor_type.value,
                    event.kind.value,
                    event.occurred_at,
                    event.source_id,
                    event.candidate_fingerprint,
                    event.catalog_version,
                    event.semantic_version,
                    event.policy_version,
                    event.execution_id,
                    event.status,
                ),
            )

    async def read(self, *, workspace_id: str, session_id: str) -> AuditTrail:
        """Read only the requested workspace/session audit stream."""

        async with self._connection_factory() as connection:
            cursor = await connection.execute(_READ_SQL, (workspace_id, session_id))
            rows = await cursor.fetchall()
        return AuditTrail(
            session_id=session_id,
            workspace_id=workspace_id,
            events=tuple(_event_from_row(row) for row in rows),
        )


def _event_from_row(row: tuple[object, ...]) -> AuditEvent:
    if len(row) != 13:
        raise RuntimeError("PostgreSQL audit store returned an invalid row")
    (
        event_id,
        session_id,
        workspace_id,
        actor_type,
        kind,
        occurred_at,
        source_id,
        candidate_fingerprint,
        catalog_version,
        semantic_version,
        policy_version,
        execution_id,
        status,
    ) = row
    required_strings = (event_id, session_id, workspace_id, actor_type, kind, status)
    optional_strings = (
        source_id,
        candidate_fingerprint,
        catalog_version,
        semantic_version,
        policy_version,
        execution_id,
    )
    if (
        not all(isinstance(value, str) for value in required_strings)
        or any(value is not None and not isinstance(value, str) for value in optional_strings)
        or not isinstance(occurred_at, datetime)
    ):
        raise RuntimeError("PostgreSQL audit store returned an invalid row")
    return AuditEvent(
        event_id=cast(str, event_id),
        session_id=cast(str, session_id),
        workspace_id=cast(str, workspace_id),
        actor_type=AuditActorType(cast(str, actor_type)),
        kind=AuditEventKind(cast(str, kind)),
        occurred_at=occurred_at,
        source_id=cast(str | None, source_id),
        candidate_fingerprint=cast(str | None, candidate_fingerprint),
        catalog_version=cast(str | None, catalog_version),
        semantic_version=cast(str | None, semantic_version),
        policy_version=cast(str | None, policy_version),
        execution_id=cast(str | None, execution_id),
        status=cast(str, status),
    )


__all__ = ["AuditConnectionFactory", "PostgresAuditStore"]
