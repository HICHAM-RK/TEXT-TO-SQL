"""Process-local optimistic Query Session repository."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime

from text_to_sql_api.application.errors import ConcurrentSessionUpdateError
from text_to_sql_api.application.query_history import HistoryRecord
from text_to_sql_api.application.reviewed_queries import (
    PREVIEW_OWNER,
    ReviewedQueryRecord,
    ReviewedQuerySnapshot,
)


class InMemoryReviewedQueryRepository:
    """Retain row-free session snapshots with optimistic versions."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], ReviewedQueryRecord] = {}
        self._updated: dict[tuple[str, str], datetime] = {}
        self._hidden: set[tuple[str, str]] = set()
        self._lock = asyncio.Lock()

    async def create(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        created_at: datetime,
    ) -> ReviewedQueryRecord:
        """Create version one or reject a duplicate session identifier."""

        key = (snapshot.session.workspace_id, snapshot.session.session_id)
        async with self._lock:
            if key in self._records:
                raise ConcurrentSessionUpdateError("Query Session already exists")
            record = ReviewedQueryRecord(snapshot=_without_rows(snapshot), version=1)
            self._updated[key] = created_at
            self._records[key] = record
            return record

    async def save(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        expected_version: int,
        updated_at: datetime,
    ) -> ReviewedQueryRecord:
        """Advance exactly one version or reject a stale writer."""

        key = (snapshot.session.workspace_id, snapshot.session.session_id)
        async with self._lock:
            current = self._records.get(key)
            if current is None:
                raise LookupError("Query Session was not found in this workspace")
            if current.version != expected_version:
                raise ConcurrentSessionUpdateError("Query Session changed concurrently")
            record = ReviewedQueryRecord(
                snapshot=_without_rows(snapshot),
                version=current.version + 1,
            )
            self._updated[key] = updated_at
            self._records[key] = record
            return record

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> ReviewedQueryRecord | None:
        """Read one workspace-owned session without exposing ephemeral rows."""

        async with self._lock:
            return self._records.get((workspace_id, session_id))

    async def history(self, workspace_id: str) -> list[HistoryRecord]:
        async with self._lock:
            rows = []
            for key, record in self._records.items():
                if key[0] != workspace_id or key in self._hidden:
                    continue
                snapshot = record.snapshot
                if snapshot.evidence and any(
                    ref.owner_id == PREVIEW_OWNER for ref in snapshot.evidence.references
                ):
                    continue
                candidate = snapshot.candidate
                rows.append(
                    HistoryRecord(
                        key[1],
                        snapshot.source_id,
                        snapshot.session.state.value,
                        snapshot.question,
                        candidate.sql if candidate else "",
                        self._updated[key],
                        candidate.binding.catalog_version if candidate else None,
                    )
                )
            return rows

    async def hide_history(self, workspace_id: str, session_id: str) -> bool:
        key = (workspace_id, session_id)
        async with self._lock:
            if key not in self._records or key in self._hidden:
                return False
            self._hidden.add(key)
            return True


def _without_rows(snapshot: ReviewedQuerySnapshot) -> ReviewedQuerySnapshot:
    return replace(snapshot, result=None)


__all__ = ["InMemoryReviewedQueryRepository"]
