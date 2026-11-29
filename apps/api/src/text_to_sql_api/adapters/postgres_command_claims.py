"""PostgreSQL idempotency claims for non-execution commands."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, cast

from text_to_sql_api.application.contracts import (
    CommandClaim,
    CommandClaimDecision,
    CommandClaimStatus,
)
from text_to_sql_api.application.errors import IdempotencyConflictError


class AsyncCommandClaimCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...

    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncCommandClaimConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncCommandClaimCursor: ...


type CommandClaimConnectionFactory = Callable[
    [], AbstractAsyncContextManager[AsyncCommandClaimConnection]
]

_LOCK_SQL = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
_SELECT_SQL = """
SELECT workspace_id, key_hash, request_fingerprint, command_kind, session_id,
       status, created_at, updated_at, rejection_type, rejection_message
FROM app_metadata.command_claims
WHERE workspace_id = %s AND key_hash = %s
"""
_INSERT_SQL = """
INSERT INTO app_metadata.command_claims (
    workspace_id, key_hash, request_fingerprint, command_kind, session_id,
    status, created_at, updated_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""
_COMPLETE_SQL = """
UPDATE app_metadata.command_claims
SET status = 'completed', updated_at = %s
WHERE workspace_id = %s AND key_hash = %s
  AND request_fingerprint = %s AND status = 'in_flight'
RETURNING workspace_id, key_hash, request_fingerprint, command_kind, session_id,
          status, created_at, updated_at, rejection_type, rejection_message
"""
_REJECT_SQL = """
UPDATE app_metadata.command_claims
SET status = 'rejected', rejection_type = %s, rejection_message = %s, updated_at = %s
WHERE workspace_id = %s AND key_hash = %s
  AND request_fingerprint = %s AND status = 'in_flight'
RETURNING workspace_id, key_hash, request_fingerprint, command_kind, session_id,
          status, created_at, updated_at, rejection_type, rejection_message
"""
_LIST_UNRESOLVED_SQL = """
SELECT workspace_id, key_hash, request_fingerprint, command_kind, session_id,
       status, created_at, updated_at, rejection_type, rejection_message
FROM app_metadata.command_claims
WHERE status = 'in_flight'
ORDER BY created_at, workspace_id, key_hash
"""
_UNKNOWN_SQL = """
UPDATE app_metadata.command_claims
SET status = 'unknown', updated_at = %s
WHERE workspace_id = %s AND key_hash = %s
  AND request_fingerprint = %s AND status = 'in_flight'
RETURNING workspace_id, key_hash, request_fingerprint, command_kind, session_id,
          status, created_at, updated_at, rejection_type, rejection_message
"""


class PostgresCommandClaimStore:
    """Persist non-execution command claims with cross-process atomicity."""

    def __init__(self, *, connection_factory: CommandClaimConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def claim(self, proposed: CommandClaim) -> CommandClaimDecision:
        if proposed.status is not CommandClaimStatus.IN_FLIGHT:
            raise ValueError("A new command claim must be in flight")
        async with self._connection_factory() as connection:
            await _lock(connection, proposed.workspace_id, proposed.key_hash)
            existing = await _read(connection, proposed.workspace_id, proposed.key_hash)
            if existing is not None:
                return CommandClaimDecision(claim=existing, acquired=False)
            await connection.execute(
                _INSERT_SQL,
                (
                    proposed.workspace_id,
                    proposed.key_hash,
                    proposed.request_fingerprint,
                    proposed.command_kind,
                    proposed.session_id,
                    proposed.status.value,
                    proposed.created_at,
                    proposed.updated_at,
                ),
            )
            return CommandClaimDecision(claim=proposed, acquired=True)

    async def complete(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        completed_at: datetime,
    ) -> CommandClaim:
        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            expected_status=CommandClaimStatus.COMPLETED,
            query=_COMPLETE_SQL,
            params=(completed_at, workspace_id, key_hash, request_fingerprint),
        )

    async def list_unresolved(self) -> tuple[CommandClaim, ...]:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(_LIST_UNRESOLVED_SQL)
            rows = await cursor.fetchall()
        return tuple(_claim_from_row(row) for row in rows)

    async def mark_unknown(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        reconciled_at: datetime,
    ) -> CommandClaim:
        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            expected_status=CommandClaimStatus.UNKNOWN,
            query=_UNKNOWN_SQL,
            params=(reconciled_at, workspace_id, key_hash, request_fingerprint),
        )

    async def reject(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        rejection_type: str,
        rejection_message: str,
        rejected_at: datetime,
    ) -> CommandClaim:
        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            expected_status=CommandClaimStatus.REJECTED,
            query=_REJECT_SQL,
            params=(
                rejection_type,
                rejection_message,
                rejected_at,
                workspace_id,
                key_hash,
                request_fingerprint,
            ),
        )

    async def _finalize(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        expected_status: CommandClaimStatus,
        query: str,
        params: tuple[object, ...],
    ) -> CommandClaim:
        async with self._connection_factory() as connection:
            await _lock(connection, workspace_id, key_hash)
            cursor = await connection.execute(query, params)
            row = await cursor.fetchone()
            if row is not None:
                return _claim_from_row(row)
            current = await _read(connection, workspace_id, key_hash)
            if current is None:
                raise LookupError("Command claim was not found")
            if current.request_fingerprint != request_fingerprint:
                raise IdempotencyConflictError(
                    "Idempotency key is already bound to a different command"
                )
            if current.status is expected_status:
                return current
            raise IdempotencyConflictError("Command claim already has a different outcome")


async def _lock(
    connection: AsyncCommandClaimConnection,
    workspace_id: str,
    key_hash: str,
) -> None:
    await connection.execute(_LOCK_SQL, (f"command:{workspace_id}:{key_hash}",))


async def _read(
    connection: AsyncCommandClaimConnection,
    workspace_id: str,
    key_hash: str,
) -> CommandClaim | None:
    cursor = await connection.execute(_SELECT_SQL, (workspace_id, key_hash))
    row = await cursor.fetchone()
    return _claim_from_row(row) if row is not None else None


def _claim_from_row(row: tuple[object, ...]) -> CommandClaim:
    if len(row) != 10:
        raise RuntimeError("PostgreSQL command claim returned an invalid row")
    (
        workspace_id,
        key_hash,
        request_fingerprint,
        command_kind,
        session_id,
        status,
        created_at,
        updated_at,
        rejection_type,
        rejection_message,
    ) = row
    required_strings = (
        workspace_id,
        key_hash,
        request_fingerprint,
        command_kind,
        session_id,
        status,
    )
    optional_strings = (rejection_type, rejection_message)
    if (
        not all(isinstance(value, str) for value in required_strings)
        or any(value is not None and not isinstance(value, str) for value in optional_strings)
        or not isinstance(created_at, datetime)
        or not isinstance(updated_at, datetime)
    ):
        raise RuntimeError("PostgreSQL command claim returned an invalid row")
    return CommandClaim(
        workspace_id=cast(str, workspace_id),
        key_hash=cast(str, key_hash),
        request_fingerprint=cast(str, request_fingerprint),
        command_kind=cast(str, command_kind),
        session_id=cast(str, session_id),
        status=CommandClaimStatus(cast(str, status)),
        created_at=created_at,
        updated_at=updated_at,
        rejection_type=cast(str | None, rejection_type),
        rejection_message=cast(str | None, rejection_message),
    )


__all__ = [
    "AsyncCommandClaimConnection",
    "CommandClaimConnectionFactory",
    "PostgresCommandClaimStore",
]
