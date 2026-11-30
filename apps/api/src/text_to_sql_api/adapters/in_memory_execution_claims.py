"""Process-local execution-claim adapter used outside durable deployments."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime

from text_to_sql_api.application.contracts import (
    ExecutionClaim,
    ExecutionClaimDecision,
    ExecutionClaimStatus,
)
from text_to_sql_api.application.errors import IdempotencyConflictError


class InMemoryExecutionClaimStore:
    """Apply execution-claim transitions atomically within one process."""

    def __init__(self) -> None:
        self._claims: dict[tuple[str, str], ExecutionClaim] = {}
        self._lock = asyncio.Lock()

    async def claim(self, proposed: ExecutionClaim) -> ExecutionClaimDecision:
        """Insert one in-flight claim or return the existing record."""

        if proposed.status is not ExecutionClaimStatus.IN_FLIGHT:
            raise ValueError("A new execution claim must be in flight")
        key = (proposed.workspace_id, proposed.key_hash)
        async with self._lock:
            existing = self._claims.get(key)
            if existing is not None:
                return ExecutionClaimDecision(claim=existing, acquired=False)
            self._claims[key] = proposed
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
        """Record the known completed outcome for an acquired claim."""

        return await self._transition(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            status=ExecutionClaimStatus.COMPLETED,
            occurred_at=completed_at,
            execution_id=execution_id,
            rejection_type=None,
            rejection_message=None,
        )

    async def mark_attempted(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        attempted_at: datetime,
    ) -> ExecutionClaim:
        """Bind an execution identifier before any attempt-side effects occur."""

        key = (workspace_id, key_hash)
        async with self._lock:
            current = self._claims.get(key)
            if current is None:
                raise LookupError("Execution claim was not found")
            if current.request_fingerprint != request_fingerprint:
                raise IdempotencyConflictError(
                    "Execution claim does not match the command fingerprint"
                )
            if current.status is not ExecutionClaimStatus.IN_FLIGHT:
                raise IdempotencyConflictError("Execution claim already has a final outcome")
            if current.execution_id is not None:
                if current.execution_id == execution_id:
                    return current
                raise IdempotencyConflictError("Execution claim already has an execution attempt")
            updated = replace(
                current,
                updated_at=attempted_at,
                execution_id=execution_id,
            )
            self._claims[key] = updated
            return updated

    async def list_unresolved(self) -> tuple[ExecutionClaim, ...]:
        """Return attempts that began but never received a durable final outcome."""

        async with self._lock:
            return tuple(
                claim
                for claim in self._claims.values()
                if claim.status is ExecutionClaimStatus.IN_FLIGHT and claim.execution_id is not None
            )

    async def mark_unknown(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        reconciled_at: datetime,
    ) -> ExecutionClaim:
        """Finalize an interrupted attempt as unknown and permanently non-retryable."""

        return await self._transition(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            status=ExecutionClaimStatus.UNKNOWN,
            occurred_at=reconciled_at,
            execution_id=execution_id,
            rejection_type=None,
            rejection_message=None,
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
        execution_id: str | None = None,
    ) -> ExecutionClaim:
        """Record one deterministic rejection that may be replayed safely."""

        return await self._transition(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            status=ExecutionClaimStatus.REJECTED,
            occurred_at=rejected_at,
            execution_id=execution_id,
            rejection_type=rejection_type,
            rejection_message=rejection_message,
        )

    async def _transition(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        status: ExecutionClaimStatus,
        occurred_at: datetime,
        execution_id: str | None,
        rejection_type: str | None,
        rejection_message: str | None,
    ) -> ExecutionClaim:
        key = (workspace_id, key_hash)
        async with self._lock:
            current = self._claims.get(key)
            if current is None:
                raise LookupError("Execution claim was not found")
            if current.request_fingerprint != request_fingerprint:
                raise IdempotencyConflictError(
                    "Execution claim does not match the command fingerprint"
                )
            if current.status is not ExecutionClaimStatus.IN_FLIGHT:
                if current.status is status:
                    return current
                raise IdempotencyConflictError("Execution claim already has a final outcome")
            if execution_id is None and current.execution_id is not None:
                raise IdempotencyConflictError("An attempted execution cannot become a rejection")
            if (
                execution_id is not None
                and current.execution_id is not None
                and current.execution_id != execution_id
            ):
                raise IdempotencyConflictError("Execution claim has a different execution attempt")
            updated = replace(
                current,
                status=status,
                updated_at=occurred_at,
                execution_id=execution_id,
                rejection_type=rejection_type,
                rejection_message=rejection_message,
            )
            self._claims[key] = updated
            return updated


__all__ = ["InMemoryExecutionClaimStore"]
