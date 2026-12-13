"""Workspace-scoped, row-free Query History over existing reviewed sessions."""

from datetime import date, datetime
from typing import Literal, cast

from fastapi import APIRouter, Body, HTTPException, Query, Request, Response
from pydantic import BaseModel

from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.errors import ConcurrentSessionUpdateError
from text_to_sql_api.application.ports import ProgressEventStore
from text_to_sql_api.application.query_history import HistoryReader, HistoryRecord
from text_to_sql_api.application.reviewed_queries import ReviewedQueryService
from text_to_sql_api.domain import DomainError
from text_to_sql_api.domain.saved_insight import InsightChart

router = APIRouter(prefix="/workspaces/{workspace_id}/history", tags=["history"])


class HistoryItem(BaseModel):
    session_id: str
    source_id: str
    title: str
    kind: str
    state: str
    timestamp: datetime
    duration_ms: int | None
    catalog_version: str | None


class HistoryPage(BaseModel):
    total: int
    succeeded: int
    failed: int
    matched: int
    sources: dict[str, str]
    items: list[HistoryItem]
    next_cursor: str | None


def key(row: HistoryRecord) -> tuple[datetime, str]:
    return row.updated_at, row.session_id


@router.get("")
@router.post("/search")
async def history(
    workspace_id: str,
    request: Request,
    search: str = Body("", embed=True, max_length=500),
    source: str = "",
    state: str = "",
    kind: Literal["", "AI Analysis", "SQL Studio"] = "",
    since: date | None = None,
    until: date | None = None,
    order: Literal["newest", "oldest"] = "newest",
    cursor: str | None = None,
    limit: int = Query(10, ge=1, le=50),
) -> HistoryPage:
    records = await cast(HistoryReader, request.app.state.query_repository).history(workspace_id)
    labels = {}
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    for sid in {r.source_id for r in records}:
        try:
            active = service.resolve_active(workspace_id=workspace_id, source_id=sid)
            labels[sid] = ", ".join(f.upload.original_name for f in active.snapshot.files)
        except (DomainError, LookupError):
            labels[sid] = f"Unavailable source · {sid}"
    needle = search.strip().casefold()
    rows = sorted(
        (
            r
            for r in records
            if (not source or r.source_id == source)
            and (not state or r.state == state)
            and (not kind or r.kind == kind)
            and (not since or r.updated_at.date() >= since)
            and (not until or r.updated_at.date() <= until)
            and (needle in r.title.casefold() or needle in r.sql.casefold())
        ),
        key=key,
        reverse=order == "newest",
    )
    count = len(rows)
    if cursor:
        try:
            timestamp, sid = cursor.split("|", 1)
            boundary = (datetime.fromisoformat(timestamp), sid)
            if boundary[0].tzinfo is None or not sid:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Invalid history cursor.") from None
        rows = [r for r in rows if (key(r) < boundary if order == "newest" else key(r) > boundary)]
    page = rows[:limit]
    items = []
    progress = cast(ProgressEventStore, request.app.state.progress_event_store)
    for row in page:
        events = await progress.read_after(
            workspace_id=workspace_id, session_id=row.session_id, after_event_id=None, limit=100
        )
        execution = [e for e in events if e.stage.value == "execute"]
        while len(events) == 100:
            events = await progress.read_after(
                workspace_id=workspace_id,
                session_id=row.session_id,
                after_event_id=events[-1].event_id,
                limit=100,
            )
            execution.extend(e for e in events if e.stage.value == "execute")
        start = next((e.occurred_at for e in execution if e.status.value == "started"), None)
        end = next(
            (
                e.occurred_at
                for e in reversed(execution)
                if e.status.value in {"completed", "failed"}
            ),
            None,
        )
        duration = max(0, round((end - start).total_seconds() * 1000)) if start and end else None
        items.append(
            HistoryItem(
                session_id=row.session_id,
                source_id=row.source_id,
                title=row.title,
                kind=row.kind,
                state=row.state,
                timestamp=row.updated_at,
                duration_ms=duration,
                catalog_version=row.catalog_version,
            )
        )
    return HistoryPage(
        total=len(records),
        succeeded=sum(r.state == "succeeded" for r in records),
        failed=sum(r.state == "failed" for r in records),
        matched=count,
        sources=labels,
        items=items,
        next_cursor=f"{page[-1].updated_at.isoformat()}|{page[-1].session_id}"
        if len(rows) > limit
        else None,
    )


@router.delete("/{session_id}", status_code=204)
async def hide(workspace_id: str, session_id: str, request: Request) -> Response:
    reader = cast(HistoryReader, request.app.state.query_repository)
    if not await reader.hide_history(workspace_id, session_id):
        raise HTTPException(404, "History entry not found.")
    return Response(status_code=204)


@router.put("/{session_id}/presentation", status_code=204)
async def save_presentation(
    workspace_id: str, session_id: str, revision: int, chart: InsightChart, request: Request
) -> Response:
    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        await service.save_presentation(workspace_id, session_id, revision, chart)
    except LookupError:
        raise HTTPException(404, "History entry unavailable") from None
    except (DomainError, ValueError, ConcurrentSessionUpdateError) as error:
        raise HTTPException(409, str(error)) from None
    return Response(status_code=204)
