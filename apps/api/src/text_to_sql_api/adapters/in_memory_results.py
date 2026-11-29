"""Ephemeral workspace-scoped storage for bounded Query Execution results."""

from __future__ import annotations

import asyncio

from text_to_sql_api.application.contracts import (
    MAX_RESULT_PAGE_SIZE,
    QueryResult,
    QueryResultPage,
)


class InMemoryResultStore:
    """Keep complete result rows in process memory only."""

    def __init__(self) -> None:
        self._results: dict[tuple[str, str], QueryResult] = {}
        self._lock = asyncio.Lock()

    async def put(
        self,
        *,
        workspace_id: str,
        session_id: str,
        result: QueryResult,
    ) -> None:
        async with self._lock:
            self._results[(workspace_id, session_id)] = result

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> QueryResult | None:
        async with self._lock:
            return self._results.get((workspace_id, session_id))

    async def page(
        self,
        *,
        workspace_id: str,
        session_id: str,
        offset: int,
        limit: int,
    ) -> QueryResultPage | None:
        if offset < 0:
            raise ValueError("Result page offset must not be negative")
        if limit <= 0 or limit > MAX_RESULT_PAGE_SIZE:
            raise ValueError(f"Result page limit must be between 1 and {MAX_RESULT_PAGE_SIZE}")
        async with self._lock:
            result = self._results.get((workspace_id, session_id))
        if result is None:
            return None
        rows = result.rows[offset : offset + limit]
        total = len(result.rows)
        return QueryResultPage(
            columns=result.columns,
            rows=rows,
            offset=offset,
            returned_count=len(rows),
            total_row_count=total,
            has_more=offset + len(rows) < total,
        )

    async def delete(self, *, workspace_id: str, session_id: str) -> None:
        async with self._lock:
            self._results.pop((workspace_id, session_id), None)


__all__ = ["InMemoryResultStore"]
