"""PostgreSQL persistence for authoritative, row-free Query Session snapshots."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol

from psycopg.types.json import Jsonb

from text_to_sql_api.adapters.reviewed_query_codec import (
    decode_reviewed_query_snapshot,
    encode_reviewed_query_snapshot,
)
from text_to_sql_api.application.errors import ConcurrentSessionUpdateError
from text_to_sql_api.application.query_history import HistoryRecord
from text_to_sql_api.application.reviewed_queries import (
    ReviewedQueryRecord,
    ReviewedQuerySnapshot,
)


class AsyncReviewedQueryCursor(Protocol):
    async def fetchall(self) -> list[tuple[object, ...]]: ...

    async def fetchone(self) -> tuple[object, ...] | None: ...


class AsyncReviewedQueryConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncReviewedQueryCursor: ...


type ReviewedQueryConnectionFactory = Callable[
    [], AbstractAsyncContextManager[AsyncReviewedQueryConnection]
]

_CREATE_SQL = """
INSERT INTO app_metadata.query_sessions (
    session_id, workspace_id, source_id, state, candidate_revision,
    snapshot, version, created_at, updated_at
)
VALUES (%s, %s, %s, %s, %s, %s, 1, %s, %s)
ON CONFLICT (session_id) DO NOTHING
RETURNING snapshot, version
"""
_SAVE_SQL = """
UPDATE app_metadata.query_sessions
SET source_id = %s,
    state = %s,
    candidate_revision = %s,
    snapshot = %s,
    version = version + 1,
    updated_at = %s
WHERE workspace_id = %s AND session_id = %s AND version = %s
RETURNING snapshot, version
"""
_GET_SQL = """
SELECT snapshot, version
FROM app_metadata.query_sessions
WHERE workspace_id = %s AND session_id = %s
"""
_EXISTS_SQL = """
SELECT version
FROM app_metadata.query_sessions
WHERE workspace_id = %s AND session_id = %s
"""


class PostgresReviewedQueryRepository:
    """Store versioned Query Session state with optimistic concurrency control."""

    def __init__(self, *, connection_factory: ReviewedQueryConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def create(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        created_at: datetime,
    ) -> ReviewedQueryRecord:
        """Create version one or reject a duplicate globally unique session id."""

        session = snapshot.session
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _CREATE_SQL,
                (
                    session.session_id,
                    session.workspace_id,
                    snapshot.source_id,
                    session.state.value,
                    session.candidate_revision,
                    Jsonb(encode_reviewed_query_snapshot(snapshot)),
                    created_at,
                    created_at,
                ),
            )
            row = await cursor.fetchone()
        if row is None:
            raise ConcurrentSessionUpdateError("Query Session already exists")
        return _record_from_row(row)

    async def save(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        expected_version: int,
        updated_at: datetime,
    ) -> ReviewedQueryRecord:
        """Advance one expected version or reject a missing/stale writer."""

        if expected_version <= 0:
            raise ValueError("Expected Query Session version must be positive")
        session = snapshot.session
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _SAVE_SQL,
                (
                    snapshot.source_id,
                    session.state.value,
                    session.candidate_revision,
                    Jsonb(encode_reviewed_query_snapshot(snapshot)),
                    updated_at,
                    session.workspace_id,
                    session.session_id,
                    expected_version,
                ),
            )
            row = await cursor.fetchone()
            if row is not None:
                return _record_from_row(row)
            exists_cursor = await connection.execute(
                _EXISTS_SQL,
                (session.workspace_id, session.session_id),
            )
            exists = await exists_cursor.fetchone()
        if exists is None:
            raise LookupError("Query Session was not found in this workspace")
        raise ConcurrentSessionUpdateError("Query Session changed concurrently")

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> ReviewedQueryRecord | None:
        """Read one workspace-owned Query Session snapshot."""

        async with self._connection_factory() as connection:
            cursor = await connection.execute(_GET_SQL, (workspace_id, session_id))
            row = await cursor.fetchone()
        return _record_from_row(row) if row is not None else None

    async def history(self, workspace_id: str) -> list[HistoryRecord]:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                """SELECT session_id, source_id, state, snapshot->>'question',
                          COALESCE(snapshot#>>'{candidate,sql}', ''), updated_at,
                          snapshot#>>'{candidate,binding,catalog_version}'
                   FROM app_metadata.query_sessions WHERE workspace_id = %s AND NOT history_hidden
                   AND NOT COALESCE(snapshot#>'{evidence,references}' @>
                       '[{"owner_id":"csv-table-preview"}]'::jsonb, false)""",
                (workspace_id,),
            )
            rows = await cursor.fetchall()
        result = []
        for sid, source, state, question, sql, timestamp, version in rows:
            if not isinstance(timestamp, datetime):
                raise RuntimeError("Invalid history timestamp")
            result.append(
                HistoryRecord(
                    str(sid),
                    str(source),
                    str(state),
                    str(question),
                    str(sql),
                    timestamp,
                    str(version) if version is not None else None,
                )
            )
        return result

    async def hide_history(self, workspace_id: str, session_id: str) -> bool:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                """UPDATE app_metadata.query_sessions SET history_hidden = true
                   WHERE workspace_id = %s AND session_id = %s AND NOT history_hidden
                   RETURNING session_id""",
                (workspace_id, session_id),
            )
            return await cursor.fetchone() is not None


def _record_from_row(row: tuple[object, ...]) -> ReviewedQueryRecord:
    if len(row) != 2:
        raise RuntimeError("PostgreSQL Query Session repository returned an invalid row")
    payload, version = row
    if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
        raise RuntimeError("PostgreSQL Query Session repository returned an invalid version")
    return ReviewedQueryRecord(
        snapshot=decode_reviewed_query_snapshot(payload),
        version=version,
    )


__all__ = [
    "AsyncReviewedQueryConnection",
    "PostgresReviewedQueryRepository",
    "ReviewedQueryConnectionFactory",
]
