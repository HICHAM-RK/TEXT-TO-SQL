"""Saved artifacts refer to the same reviewed sessions used by Studio and History."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, field_validator

from text_to_sql_api.api.routes.reviewed_queries import (
    IdempotencyKeyHeader,
    ResultPageResponse,
    export_reviewed_query,
    get_reviewed_query_result_page,
)
from text_to_sql_api.api.routes.studio import Draft, Review, validate
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.saved_insights import InsightService
from text_to_sql_api.domain import DomainError
from text_to_sql_api.domain.saved_insight import InsightChart, SavedInsight

router = APIRouter(prefix="/workspaces/{workspace}/insights", tags=["saved-insights"])


class Note(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=800)

    @field_validator("title")
    @classmethod
    def title_required(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter an insight title.")
        return value.strip()


class Save(Note):
    insight_id: UUID
    session: str
    revision: int | None = Field(default=None, ge=1)
    chart: InsightChart = InsightChart()
    retain_preview: bool = False


class Edit(Note):
    version: int = Field(ge=1)


class Version(BaseModel):
    version: int = Field(ge=1)


class RefreshResult(Version):
    session: str


class Card(BaseModel):
    record: SavedInsight
    preview: tuple[tuple[str, float], ...]
    row_count: int
    columns: tuple[str, ...]
    truncated: bool


class Library(BaseModel):
    items: list[Card]
    sources: dict[str, str]
    total: int
    matched: int
    next_cursor: str | None


def service(request: Request) -> InsightService:
    return cast(InsightService, request.app.state.insights)


async def owned(request: Request, workspace: str, insight_id: UUID) -> SavedInsight:
    record = await service(request).repository.get(workspace, str(insight_id))
    if record is None:
        raise HTTPException(404, "Saved insight not found.")
    return record


async def card(svc: InsightService, record: SavedInsight) -> Card:
    points = record.points
    if not points and not record.retain_preview and await svc.matches(record):
        points = await svc.preview(record.workspace_id, record.current_session, record.chart)
        if not await svc.matches(record):
            points = ()
    return Card(
        record=record,
        preview=points,
        row_count=record.run.row_count,
        columns=record.run.columns,
        truncated=record.run.truncated,
    )


@router.post("")
async def save(workspace: str, command: Save, request: Request) -> Card:
    svc = service(request)
    try:
        snapshot = await svc.completed(workspace, command.session)
        sources = cast(CsvSourceService, request.app.state.csv_source_service)
        try:
            active = sources.resolve_active(workspace_id=workspace, source_id=snapshot.source_id)
            source_name = ", ".join(f.upload.original_name for f in active.snapshot.files)
        except (DomainError, LookupError):
            source_name = snapshot.source_id
        record = await svc.save(
            workspace,
            str(command.insight_id),
            command.session,
            source_name,
            command.title,
            command.description,
            command.chart,
            command.retain_preview,
            command.revision,
        )
    except LookupError:
        raise HTTPException(404, "Completed query not found.") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    return await card(svc, record)


@router.get("")
async def library(
    workspace: str,
    request: Request,
    search: str = Query("", max_length=240),
    source: str = "",
    sort: Literal["saved", "updated", "title"] = "saved",
    cursor: str = "",
    limit: int = Query(24, ge=1, le=48),
) -> Library:
    svc = service(request)
    records = await svc.repository.list(workspace)
    needle = search.strip().casefold()
    rows = [
        r
        for r in records
        if (not source or r.source_id == source)
        and (needle in r.title.casefold() or needle in r.description.casefold())
    ]

    def order(r: SavedInsight) -> str:
        if sort == "title":
            return r.title.casefold() + "|" + r.insight_id
        return (r.created_at if sort == "saved" else r.updated_at).isoformat() + "|" + r.insight_id

    rows.sort(key=order, reverse=sort != "title")
    matched = len(rows)
    if cursor:
        rows = [r for r in rows if (order(r) > cursor if sort == "title" else order(r) < cursor)]
    return Library(
        items=[await card(svc, r) for r in rows[:limit]],
        sources={r.source_id: r.source_name for r in records},
        total=len(records),
        matched=matched,
        next_cursor=order(rows[limit - 1]) if len(rows) > limit else None,
    )


class LibraryFilters(BaseModel):
    search: str = Field("", max_length=240)
    source: str = ""
    sort: Literal["saved", "updated", "title"] = "saved"
    cursor: str = ""
    limit: int = Field(24, ge=1, le=48)


@router.post("/search")
async def search_library(workspace: str, filters: LibraryFilters, request: Request) -> Library:
    return await library(
        workspace,
        request,
        filters.search,
        filters.source,
        filters.sort,
        filters.cursor,
        filters.limit,
    )


@router.get("/{insight_id}")
async def detail(workspace: str, insight_id: UUID, request: Request) -> Card:
    return await card(service(request), await owned(request, workspace, insight_id))


def check_version(record: SavedInsight, expected: int) -> None:
    if record.version != expected:
        raise HTTPException(409, "This insight changed. Reopen it before trying again.")


async def update(request: Request, old: SavedInsight, new: SavedInsight) -> Card:
    svc = service(request)
    value = replace(new, version=old.version + 1, updated_at=datetime.now(UTC))
    if old.current_session != value.current_session and not await svc.matches(value):
        raise HTTPException(409, "The refreshed query revision changed.")
    if not await svc.repository.write(value, old.version):
        raise HTTPException(409, "The saved insight changed during this action.")
    return await card(svc, value)


@router.post("/{insight_id}/edit")
async def edit(workspace: str, insight_id: UUID, command: Edit, request: Request) -> Card:
    record = await owned(request, workspace, insight_id)
    if (record.title, record.description) == (command.title, command.description):
        return await card(service(request), record)
    check_version(record, command.version)
    return await update(
        request, record, replace(record, title=command.title, description=command.description)
    )


@router.delete("/{insight_id}", status_code=204)
async def delete(workspace: str, insight_id: UUID, version: int, request: Request) -> Response:
    record = await owned(request, workspace, insight_id)
    if not await service(request).repository.delete(workspace, record.insight_id, version):
        raise HTTPException(409, "The saved insight changed. Reopen it before deleting.")
    return Response(status_code=204)


@router.post("/{insight_id}/prepare")
async def prepare(
    workspace: str,
    insight_id: UUID,
    command: Version,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> Review:
    record = await owned(request, workspace, insight_id)
    check_version(record, command.version)
    sources = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        source = await sources.read_catalog(
            workspace_id=workspace, source_id=record.source_id, verify_uploads=True
        )
    except (DomainError, LookupError):
        raise HTTPException(409, "The original source is unavailable or has changed.") from None
    if source.catalog.version != record.origin.catalog_version:
        raise HTTPException(409, "The original catalog version has changed.")
    return await validate(
        record.source_id,
        Draft(
            workspace_id=workspace, catalog_version=source.catalog.version, sql=record.origin.sql
        ),
        request,
        idempotency_key,
    )


@router.post("/{insight_id}/refresh")
async def refresh(
    workspace: str, insight_id: UUID, command: RefreshResult, request: Request
) -> Card:
    svc = service(request)
    record = await owned(request, workspace, insight_id)
    if record.current_session == command.session and record.refreshed_at is not None:
        return await card(svc, record)
    check_version(record, command.version)
    try:
        result = await svc.completed(workspace, command.session)
    except (LookupError, ValueError):
        raise HTTPException(
            409, "Refresh requires a newly approved, successful execution."
        ) from None
    sql = result.candidate
    approval = result.session.approval
    if (
        not sql
        or not approval
        or sql.sql != record.origin.sql
        or result.source_id != record.source_id
        or sql.binding.catalog_version != record.origin.catalog_version
        or approval.granted_at < record.updated_at
    ):
        raise HTTPException(409, "The execution does not match this saved query and source.")
    points = (
        await svc.preview(workspace, command.session, record.chart) if record.retain_preview else ()
    )
    return await update(
        request,
        record,
        replace(
            record,
            current_session=command.session,
            run=await svc.run_metadata(result),
            points=points,
            refreshed_at=datetime.now(UTC),
        ),
    )


async def verify_snapshot(request: Request, record: SavedInsight, version: int) -> None:
    check_version(record, version)
    if not await service(request).matches(record):
        raise HTTPException(409, "Rows for this saved revision are no longer available.")


@router.get("/{insight_id}/rows")
async def rows(
    workspace: str, insight_id: UUID, version: int, request: Request
) -> ResultPageResponse:
    record = await owned(request, workspace, insight_id)
    await verify_snapshot(request, record, version)
    page = await get_reviewed_query_result_page(
        record.current_session, workspace, request, limit=10
    )
    await verify_snapshot(request, record, version)
    return page


@router.get("/{insight_id}/export.csv")
async def export(workspace: str, insight_id: UUID, version: int, request: Request) -> Response:
    record = await owned(request, workspace, insight_id)
    await verify_snapshot(request, record, version)
    response = await export_reviewed_query(record.current_session, workspace, request)
    await verify_snapshot(request, record, version)
    return response
