"""Process-local idempotency claims for non-execution commands."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime

from text_to_sql_api.application.contracts import (
    CommandClaim,
    CommandClaimDecision,
    CommandClaimStatus,
)
from text_to_sql_api.application.errors import IdempotencyConflictError


class InMemoryCommandClaimStore:
    """Apply command-claim transitions atomically within one process."""

    def __init__(self) -> None:
        self._claims: dict[tuple[str, str], CommandClaim] = {}
        self._lock = asyncio.Lock()

    async def claim(self, proposed: CommandClaim) -> CommandClaimDecision:
        if proposed.status is not CommandClaimStatus.IN_FLIGHT:
            raise ValueError("A new command claim must be in flight")
        key = (proposed.workspace_id, proposed.key_hash)
        async with self._lock:
            existing = self._claims.get(key)
            if existing is not None:
                return CommandClaimDecision(claim=existing, acquired=False)
            self._claims[key] = proposed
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
            status=CommandClaimStatus.COMPLETED,
            occurred_at=completed_at,
            rejection_type=None,
            rejection_message=None,
        )

    async def list_unresolved(self) -> tuple[CommandClaim, ...]:
        async with self._lock:
            return tuple(
                claim
                for claim in self._claims.values()
                if claim.status is CommandClaimStatus.IN_FLIGHT
            )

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
            status=CommandClaimStatus.UNKNOWN,
            occurred_at=reconciled_at,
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
    ) -> CommandClaim:
        return await self._finalize(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            status=CommandClaimStatus.REJECTED,
            occurred_at=rejected_at,
            rejection_type=rejection_type,
            rejection_message=rejection_message,
        )

    async def _finalize(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        status: CommandClaimStatus,
        occurred_at: datetime,
        rejection_type: str | None,
        rejection_message: str | None,
    ) -> CommandClaim:
        key = (workspace_id, key_hash)
        async with self._lock:
            current = self._claims.get(key)
            if current is None:
                raise LookupError("Command claim was not found")
            if current.request_fingerprint != request_fingerprint:
                raise IdempotencyConflictError(
                    "Idempotency key is already bound to a different command"
                )
            if current.status is not CommandClaimStatus.IN_FLIGHT:
                if current.status is status:
                    return current
                raise IdempotencyConflictError("Command claim already has a final outcome")
            updated = replace(
                current,
                status=status,
                updated_at=occurred_at,
                rejection_type=rejection_type,
                rejection_message=rejection_message,
            )
            self._claims[key] = updated
            return updated


__all__ = ["InMemoryCommandClaimStore"]
