"""Saved insight eligibility, preview projection and versioned persistence contract."""

import re
from datetime import UTC, datetime
from math import isfinite
from typing import Protocol

from text_to_sql_api.application.reviewed_queries import ReviewedQueryService, ReviewedQuerySnapshot
from text_to_sql_api.domain import InvalidTransitionError, QuerySessionState
from text_to_sql_api.domain.saved_insight import (
    InsightChart,
    InsightOrigin,
    InsightRun,
    SavedInsight,
)


class InsightRepository(Protocol):
    async def list(self, workspace: str) -> list[SavedInsight]: ...
    async def get(self, workspace: str, insight_id: str) -> SavedInsight | None: ...
    async def write(self, value: SavedInsight, expected: int) -> bool: ...
    async def delete(self, workspace: str, insight_id: str, expected: int) -> bool: ...


class InsightService:
    def __init__(self, repository: InsightRepository, queries: ReviewedQueryService) -> None:
        self.repository = repository
        self.queries = queries

    async def completed(self, workspace: str, session: str) -> ReviewedQuerySnapshot:
        snapshot = await self.queries.get(workspace_id=workspace, session_id=session)
        if (
            snapshot.session.state != QuerySessionState.SUCCEEDED
            or snapshot.candidate is None
            or snapshot.result_summary is None
        ):
            raise ValueError("Only a successfully executed query can be saved.")
        return snapshot

    async def run_metadata(self, snapshot: ReviewedQuerySnapshot) -> InsightRun:
        session = snapshot.session
        summary = snapshot.result_summary
        candidate = snapshot.candidate
        assert summary is not None and candidate is not None
        start = end = None
        after = None
        while True:
            events = await self.queries.progress_after(
                workspace_id=session.workspace_id,
                session_id=session.session_id,
                after_event_id=after,
                limit=100,
            )
            for event in events:
                if event.stage.value == "execute":
                    if event.status.value == "started":
                        start = event.occurred_at
                    elif event.status.value == "completed":
                        end = event.occurred_at
            if len(events) < 100:
                break
            after = events[-1].event_id
        ms = max(0, round((end - start).total_seconds() * 1000)) if start and end else None
        return InsightRun(
            session.candidate_revision,
            candidate.binding.candidate_fingerprint,
            summary.columns,
            summary.row_count,
            summary.is_truncated,
            ms,
        )

    async def matches(self, record: SavedInsight) -> bool:
        current = await self.queries.get(
            workspace_id=record.workspace_id, session_id=record.current_session
        )
        return bool(
            current.session.state == QuerySessionState.SUCCEEDED
            and current.candidate
            and current.session.candidate_revision == record.run.revision
            and current.candidate.binding.candidate_fingerprint == record.run.fingerprint
        )

    async def preview(
        self, workspace: str, session: str, chart: InsightChart
    ) -> tuple[tuple[str, float], ...]:
        if chart.kind == "table" or chart.category == chart.measure:
            return ()
        try:
            page = await self.queries.result_page(
                workspace_id=workspace,
                session_id=session,
                offset=chart.offset if chart.sort_column < 0 else 0,
                limit=10 if chart.sort_column < 0 else 200,
            )
        except InvalidTransitionError:
            return ()
        if min(chart.category, chart.measure) < 0 or max(chart.category, chart.measure) >= len(
            page.columns
        ):
            return ()
        rows = list(page.rows)
        if chart.sort_column >= 0:
            if chart.sort_column >= len(page.columns):
                return ()
            while page.has_more:
                page = await self.queries.result_page(
                    workspace_id=workspace, session_id=session, offset=len(rows), limit=200
                )
                if not page.rows:
                    return ()
                rows.extend(page.rows)

            def sort_key(row: tuple[object, ...]) -> tuple[bool, list[tuple[int, str | float]]]:
                cell = row[chart.sort_column]
                if isinstance(cell, (int, float)):
                    return True, [(0, float(cell))]
                parts = re.split(r"(\d+)", str(cell).casefold())
                return cell is not None, [
                    (0, int(v)) if v.isdigit() else (1, v) for v in parts if v
                ]

            rows.sort(key=sort_key, reverse=chart.descending)
            rows = rows[chart.offset : chart.offset + 10]
        points = []
        for row in rows:
            label, measure = row[chart.category], row[chart.measure]
            if label is None or measure is None or isinstance(measure, bool):
                return ()
            try:
                value = float(str(measure))
            except (TypeError, ValueError, OverflowError):
                return ()
            if not isfinite(value):
                return ()
            points.append((str(label)[:160], value))
        return tuple(points)

    async def save(
        self,
        workspace: str,
        insight_id: str,
        session: str,
        source_name: str,
        title: str,
        description: str,
        chart: InsightChart,
        retain: bool,
        revision: int | None = None,
    ) -> SavedInsight:
        snapshot = await self.completed(workspace, session)
        if revision is not None and revision != snapshot.session.candidate_revision:
            raise ValueError("The reviewed revision changed. Reopen the result before saving.")
        points = await self.preview(workspace, session, chart) if retain else ()
        candidate = snapshot.candidate
        assert candidate is not None
        binding = candidate.binding
        origin = InsightOrigin(
            snapshot.question,
            candidate.sql,
            binding.candidate_fingerprint,
            snapshot.session.candidate_revision,
            binding.catalog_version,
            binding.semantic_version,
            binding.policy_version,
            snapshot.plan.relation_names if snapshot.plan else (),
        )
        run = await self.run_metadata(snapshot)
        now = datetime.now(UTC)
        record = SavedInsight(
            insight_id,
            workspace,
            session,
            session,
            snapshot.source_id,
            source_name,
            title,
            description,
            origin,
            run,
            chart,
            retain,
            points,
            now,
            now,
        )
        if not await self.matches(record):
            raise ValueError("The completed revision changed while saving.")
        if await self.repository.write(record, 0):
            return record
        existing = await self.repository.get(workspace, insight_id)
        if existing and (
            existing.original_session,
            existing.title,
            existing.description,
            existing.chart,
            existing.retain_preview,
        ) == (session, title, description, chart, retain):
            return existing
        raise ValueError("This save identifier already belongs to a different insight.")
