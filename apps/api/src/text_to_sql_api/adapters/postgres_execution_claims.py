"""PostgreSQL execution-claim storage with cross-process atomicity."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, cast

from text_to_sql_api.application.contracts import (
    ExecutionClaim,
    ExecutionClaimDecision,
    ExecutionClaimStatus,
)
from text_to_sql_api.application.errors import IdempotencyConflictError

type ClaimRow = tuple[object, ...]


class AsyncClaimCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...


class AsyncClaimConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncClaimCursor: ...


type ClaimConnectionFactory = Callable[[], AbstractAsyncContextManager[AsyncClaimConnection]]

_LOCK_SQL = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
_SELECT_SQL = """
SELECT workspace_id, key_hash, request_fingerprint, session_id, status,
       created_at, updated_at, execution_id, rejection_type, rejection_message
FROM app_metadata.execution_claims
WHERE workspace_id = %s AND key_hash = %s
"""
_INSERT_SQL = """
INSERT INTO app_metadata.execution_claims (
    workspace_id, key_hash, request_fingerprint, session_id, status,
    created_at, updated_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""
_COMPLETE_SQL = """
UPDATE app_metadata.execution_claims
SET status = 'completed', execution_id = %s, updated_at = %s
WHERE workspace_id = %s AND key_hash = %s
  AND request_fingerprint = %s AND status = 'in_flight'
RETURNING workspace_id, key_hash, request_fingerprint, session_id, status,
          created_at, updated_at, execution_id, rejection_type, rejection_message
"""
_REJECT_SQL = """
UPDATE app_metadata.execution_claims
SET status = 'rejected', rejection_type = %s, rejection_message = %s, updated_at = %s
WHERE workspace_id = %s AND key_hash = %s
  AND request_fingerprint = %s AND status = 'in_flight'
RETURNING workspace_id, key_hash, request_fingerprint, session_id, status,
          created_at, updated_at, execution_id, rejection_type, rejection_message
"""


class PostgresExecutionClaimStore:
    """Persist execution claims using transaction-scoped advisory locks."""

    def __init__(self, *, connection_factory: ClaimConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def claim(self, proposed: ExecutionClaim) -> ExecutionClaimDecision:
        """Atomically acquire a new claim or return the existing binding."""

        if proposed.status is not ExecutionClaimStatus.IN_FLIGHT:
            raise ValueError("A new execution claim must be in flight")
        async with self._connection_factory() as connection:
            await _lock(connection, proposed.workspace_id, proposed.key_hash)
            existing = await _read(connection, proposed.workspace_id, proposed.key_hash)
            if existing is not None:
                return ExecutionClaimDecision(claim=existing, acquired=False)
            await connection.execute(
                _INSERT_SQL,
                (
                    proposed.workspace_id,
                    proposed.key_hash,
                    proposed.request_fingerprint,
                    proposed.session_id,
                    proposed.status.value,
                    proposed.created_at,
                    proposed.updated_at,
                ),
            )
            return ExecutionClaimDecision(claim=proposed, acquired=True)

    async def complete(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        completed_at: datetime,
    ) -> ExecutionClaim:
        """Finalize an in-flight claim as completed exactly once."""

        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            expected_status=ExecutionClaimStatus.COMPLETED,
            query=_COMPLETE_SQL,
            params=(
                execution_id,
                completed_at,
                workspace_id,
                key_hash,
                request_fingerprint,
            ),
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
    ) -> ExecutionClaim:
        """Finalize an in-flight claim as a deterministic rejection."""

        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            expected_status=ExecutionClaimStatus.REJECTED,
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
        expected_status: ExecutionClaimStatus,
        query: str,
        params: tuple[object, ...],
    ) -> ExecutionClaim:
        async with self._connection_factory() as connection:
            await _lock(connection, workspace_id, key_hash)
            cursor = await connection.execute(query, params)
            updated_row = await cursor.fetchone()
            if updated_row is not None:
                return _claim_from_row(updated_row)
            current = await _read(connection, workspace_id, key_hash)
            if current is None:
                raise LookupError("Execution claim was not found")
            if current.request_fingerprint != request_fingerprint:
                raise IdempotencyConflictError(
                    "Execution claim does not match the command fingerprint"
                )
            if current.status is expected_status:
                return current
            raise IdempotencyConflictError("Execution claim already has a different outcome")


async def _lock(
    connection: AsyncClaimConnection,
    workspace_id: str,
    key_hash: str,
) -> None:
    await connection.execute(_LOCK_SQL, (f"{workspace_id}:{key_hash}",))


async def _read(
    connection: AsyncClaimConnection,
    workspace_id: str,
    key_hash: str,
) -> ExecutionClaim | None:
    cursor = await connection.execute(_SELECT_SQL, (workspace_id, key_hash))
    row = await cursor.fetchone()
    return _claim_from_row(row) if row is not None else None


def _claim_from_row(row: ClaimRow) -> ExecutionClaim:
    if len(row) != 10:
        raise RuntimeError("PostgreSQL execution claim returned an invalid row")
    (
        workspace_id,
        key_hash,
        request_fingerprint,
        session_id,
        status,
        created_at,
        updated_at,
        execution_id,
        rejection_type,
        rejection_message,
    ) = row
    if (
        not all(
            isinstance(value, str)
            for value in (workspace_id, key_hash, request_fingerprint, session_id, status)
        )
        or not isinstance(created_at, datetime)
        or not isinstance(updated_at, datetime)
    ):
        raise RuntimeError("PostgreSQL execution claim returned an invalid row")
    optional_strings = (execution_id, rejection_type, rejection_message)
    if any(value is not None and not isinstance(value, str) for value in optional_strings):
        raise RuntimeError("PostgreSQL execution claim returned an invalid row")
    return ExecutionClaim(
        workspace_id=cast(str, workspace_id),
        key_hash=cast(str, key_hash),
        request_fingerprint=cast(str, request_fingerprint),
        session_id=cast(str, session_id),
        status=ExecutionClaimStatus(cast(str, status)),
        created_at=created_at,
        updated_at=updated_at,
        execution_id=cast(str | None, execution_id),
        rejection_type=cast(str | None, rejection_type),
        rejection_message=cast(str | None, rejection_message),
    )


__all__ = ["ClaimConnectionFactory", "PostgresExecutionClaimStore"]
