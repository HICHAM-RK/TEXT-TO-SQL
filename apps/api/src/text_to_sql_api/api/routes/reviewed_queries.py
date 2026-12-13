"""Stage 2 reviewed Query Session commands."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import suppress
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, cast

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ValidationError
from starlette.responses import StreamingResponse

from text_to_sql_api.adapters.http_models import ProviderError
from text_to_sql_api.api.local_ai import require_local_ai
from text_to_sql_api.application.contracts import MAX_RESULT_PAGE_SIZE, ProgressEvent
from text_to_sql_api.application.errors import (
    ConcurrentSessionUpdateError,
    IdempotencyConflictError,
    IdempotencyInProgressError,
)
from text_to_sql_api.application.ports import ModelProvider
from text_to_sql_api.application.result_interpretation import interpret_result
from text_to_sql_api.application.reviewed_queries import (
    PREVIEW_PREFIX,
    ReviewedQueryService,
    ReviewedQuerySnapshot,
)
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import DomainError
from text_to_sql_api.domain.saved_insight import InsightChart

router = APIRouter(tags=["query-sessions"])

type ApiScalar = str | int | float | bool | date | datetime | Decimal | None
type IdempotencyKeyHeader = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=1, max_length=200),
]


class StartReviewedQueryRequest(BaseModel):
    workspace_id: str
    source_id: str
    question: str
    parent_session_id: str | None = None
    use_model: bool = False


class PreviewRequest(BaseModel):
    workspace_id: str
    relation: str


class WorkspaceCommand(BaseModel):
    workspace_id: str


class ReviseSqlCandidateRequest(BaseModel):
    workspace_id: str
    sql: str


class QuerySessionResponse(BaseModel):
    session_id: str
    workspace_id: str
    state: str
    candidate_revision: int


class EvidenceReferenceResponse(BaseModel):
    reference_id: str
    kind: str
    owner_id: str
    version: str
    excerpt: str
    retrieval_reason: str


class EvidenceResponse(BaseModel):
    bundle_id: str
    references: list[EvidenceReferenceResponse]


class QueryPlanResponse(BaseModel):
    plan_id: str
    source_id: str
    catalog_version: str
    relation_names: list[str]
    relationship_ids: list[str]
    selected_fields: list[str]
    unresolved_assumptions: list[str]


class CandidateResponse(BaseModel):
    candidate_id: str
    sql: str
    dialect: str
    fingerprint: str
    source_id: str
    catalog_version: str
    semantic_version: str
    policy_version: str


class ValidationResponse(BaseModel):
    disposition: str
    checks: list[str]
    warnings: list[str]


class ApprovalResponse(BaseModel):
    approval_id: str
    status: str
    granted_at: datetime
    consumed_at: datetime | None


class ResultResponse(BaseModel):
    columns: list[str]
    rows: list[list[ApiScalar]]
    is_truncated: bool


class ResultSummaryResponse(BaseModel):
    columns: list[str]
    row_count: int
    is_truncated: bool
    display_summary: str
    export_reference: str | None


class ResultPageResponse(BaseModel):
    columns: list[str]
    rows: list[list[ApiScalar]]
    offset: int
    returned_count: int
    total_row_count: int
    has_more: bool


class ReviewedQueryResponse(BaseModel):
    resolved_question: str | None = None
    presentation: InsightChart | None = None
    parent_session_id: str | None = None
    question: str
    session: QuerySessionResponse
    evidence: EvidenceResponse | None
    plan: QueryPlanResponse | None
    candidate: CandidateResponse | None
    validation: ValidationResponse | None
    approval: ApprovalResponse | None
    result: ResultResponse | None
    result_summary: ResultSummaryResponse | None


@router.post("/sources/{source_id}/catalog/preview", status_code=status.HTTP_201_CREATED)
async def prepare_preview(
    source_id: str,
    command: PreviewRequest,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> ReviewedQueryResponse:
    """Prepare a fixed preview for separate approval and bounded execution."""
    return await start_reviewed_query(
        StartReviewedQueryRequest(
            workspace_id=command.workspace_id,
            source_id=source_id,
            question=PREVIEW_PREFIX + command.relation,
        ),
        request,
        idempotency_key,
    )


@router.post(
    "/query-sessions",
    response_model=ReviewedQueryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_reviewed_query(
    command: StartReviewedQueryRequest,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> ReviewedQueryResponse:
    """Prepare the reviewed query or return a visible abstention."""

    if command.use_model:
        require_local_ai(request, cast(Settings, request.app.state.settings))
    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        snapshot = await service.start(
            workspace_id=command.workspace_id,
            source_id=command.source_id,
            question=command.question,
            parent_session_id=command.parent_session_id,
            use_model=command.use_model,
            idempotency_key=idempotency_key,
        )
    except LookupError:
        raise _not_found() from None
    except (
        DomainError,
        ConcurrentSessionUpdateError,
        IdempotencyConflictError,
        IdempotencyInProgressError,
    ) as error:
        raise _conflict(error) from None
    return _response_from(snapshot)


@router.post(
    "/query-sessions/{session_id}/sql-candidates",
    response_model=ReviewedQueryResponse,
)
async def revise_sql_candidate(
    session_id: str,
    command: ReviseSqlCandidateRequest,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> ReviewedQueryResponse:
    """Create and validate a new user-authored SQL Candidate revision."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        snapshot = await service.revise_sql(
            session_id=session_id,
            workspace_id=command.workspace_id,
            sql=command.sql,
            idempotency_key=idempotency_key,
        )
    except LookupError:
        raise _not_found() from None
    except (
        DomainError,
        ConcurrentSessionUpdateError,
        IdempotencyConflictError,
        IdempotencyInProgressError,
    ) as error:
        raise _conflict(error) from None
    return _response_from(snapshot)


@router.post(
    "/query-sessions/{session_id}/approvals",
    response_model=ReviewedQueryResponse,
)
async def approve_reviewed_query(
    session_id: str,
    command: WorkspaceCommand,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> ReviewedQueryResponse:
    """Approve the exact server-side candidate for one execution."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        snapshot = await service.approve(
            session_id=session_id,
            workspace_id=command.workspace_id,
            idempotency_key=idempotency_key,
        )
    except LookupError:
        raise _not_found() from None
    except (
        DomainError,
        ConcurrentSessionUpdateError,
        IdempotencyConflictError,
        IdempotencyInProgressError,
    ) as error:
        raise _conflict(error) from None
    return _response_from(snapshot)


@router.post(
    "/query-sessions/{session_id}/executions",
    response_model=ReviewedQueryResponse,
)
async def execute_reviewed_query(
    session_id: str,
    command: WorkspaceCommand,
    request: Request,
    idempotency_key: IdempotencyKeyHeader,
) -> ReviewedQueryResponse:
    """Execute one consumed Approval through the bounded source adapter."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    execution_task = asyncio.create_task(
        service.execute(
            session_id=session_id,
            workspace_id=command.workspace_id,
            idempotency_key=idempotency_key,
        )
    )
    disconnect_task = asyncio.create_task(_wait_for_disconnect(request))
    try:
        completed, _ = await asyncio.wait(
            (execution_task, disconnect_task),
            return_when=asyncio.FIRST_COMPLETED,
        )
        if disconnect_task in completed:
            execution_task.cancel()
            with suppress(asyncio.CancelledError):
                await execution_task
            raise HTTPException(status_code=499, detail="Client disconnected")
        snapshot = await execution_task
    except LookupError:
        raise _not_found() from None
    except DomainError as error:
        raise _conflict(error) from None
    except (
        ConcurrentSessionUpdateError,
        IdempotencyConflictError,
        IdempotencyInProgressError,
    ) as error:
        raise _conflict(error) from None
    finally:
        disconnect_task.cancel()
        with suppress(asyncio.CancelledError):
            await disconnect_task
    return _response_from(snapshot)


async def _wait_for_disconnect(request: Request) -> None:
    """Yield to execution, then monitor transport loss without reading private payloads."""

    await asyncio.sleep(0)
    while True:
        message = await request.receive()
        if message["type"] == "http.disconnect":
            return


@router.get(
    "/query-sessions/{session_id}",
    response_model=ReviewedQueryResponse,
)
async def get_reviewed_query(
    session_id: str,
    workspace_id: str,
    request: Request,
) -> ReviewedQueryResponse:
    """Read the current authoritative state after a command or network failure."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        snapshot = await service.get(
            session_id=session_id,
            workspace_id=workspace_id,
        )
    except LookupError:
        raise _not_found() from None
    return _response_from(snapshot)


@router.get("/query-sessions/{session_id}/events")
async def stream_reviewed_query_events(
    session_id: str,
    workspace_id: str,
    request: Request,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    follow: bool = True,
) -> StreamingResponse:
    """Replay and optionally follow safe ordered Query Session progress."""

    after_event_id = _parse_last_event_id(last_event_id)
    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        initial_events = await service.progress_after(
            session_id=session_id,
            workspace_id=workspace_id,
            after_event_id=after_event_id,
        )
    except LookupError:
        raise _not_found() from None

    async def event_stream() -> AsyncIterator[str]:
        cursor = after_event_id or 0
        pending = initial_events
        while True:
            for event in pending:
                if await request.is_disconnected():
                    return
                cursor = event.event_id
                yield _sse_progress_event(event)
            if not follow or await request.is_disconnected():
                return
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)
            pending = await service.progress_after(
                session_id=session_id,
                workspace_id=workspace_id,
                after_event_id=cursor,
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/query-sessions/{session_id}/export.csv")
async def export_reviewed_query(
    session_id: str,
    workspace_id: str,
    request: Request,
) -> Response:
    """Download one completed bounded result as a spreadsheet-safe CSV."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        content = await service.export_csv(
            session_id=session_id,
            workspace_id=workspace_id,
        )
    except LookupError:
        raise _not_found() from None
    except DomainError as error:
        raise _conflict(error) from None
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="query-result.csv"'},
    )


@router.get(
    "/query-sessions/{session_id}/results",
    response_model=ResultPageResponse,
)
async def get_reviewed_query_result_page(
    session_id: str,
    workspace_id: str,
    request: Request,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=MAX_RESULT_PAGE_SIZE)] = 100,
) -> ResultPageResponse:
    """Read one bounded page while complete rows remain in ephemeral memory."""

    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        page = await service.result_page(
            session_id=session_id,
            workspace_id=workspace_id,
            offset=offset,
            limit=limit,
        )
    except LookupError:
        raise _not_found() from None
    except DomainError as error:
        raise _conflict(error) from None
    return ResultPageResponse(
        columns=list(page.columns),
        rows=[list(row) for row in page.rows],
        offset=page.offset,
        returned_count=page.returned_count,
        total_row_count=page.total_row_count,
        has_more=page.has_more,
    )


class InterpretationRequest(BaseModel):
    workspace_id: str
    revision: int


@router.post("/query-sessions/{session_id}/interpretation")
async def interpretation(
    session_id: str, command: InterpretationRequest, request: Request
) -> dict[str, str]:
    require_local_ai(request, cast(Settings, request.app.state.settings))
    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    provider = cast(ModelProvider, request.app.state.ai_providers)
    try:
        snapshot = await service.get(session_id=session_id, workspace_id=command.workspace_id)
        if (
            snapshot.session.candidate_revision != command.revision
            or snapshot.result_summary is None
            or snapshot.result_summary.is_truncated
        ):
            raise ValueError("Interpretation requires a complete result from this query revision.")
        page = await service.result_page(
            session_id=session_id,
            workspace_id=command.workspace_id,
            offset=0,
            limit=MAX_RESULT_PAGE_SIZE,
        )
        observation = await interpret_result(
            provider, snapshot.resolved_question or snapshot.question, page
        )
        latest = await service.get(session_id=session_id, workspace_id=command.workspace_id)
        if latest.session.candidate_revision != command.revision:
            raise ValueError("The query changed. Reopen its current result.")
    except LookupError:
        raise _not_found() from None
    except DomainError as error:
        raise _conflict(error) from None
    except ProviderError as error:
        raise HTTPException(502, str(error)) from None
    except ValueError as error:
        if isinstance(error, ValidationError):
            raise HTTPException(502, "The model returned an invalid observation.") from None
        raise HTTPException(409, str(error)) from None
    return {"observation": observation}


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Query Session was not found in this workspace",
    )


def _parse_last_event_id(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Last-Event-ID must be a non-negative integer",
        ) from None
    if parsed < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Last-Event-ID must be a non-negative integer",
        )
    return parsed


def _sse_progress_event(event: ProgressEvent) -> str:
    data = json.dumps(
        {
            "stage": event.stage.value,
            "status": event.status.value,
            "display_message": event.display_message,
            "artifact_reference": event.artifact_reference,
            "occurred_at": event.occurred_at.isoformat(),
        },
        separators=(",", ":"),
    )
    return f"id: {event.event_id}\nevent: progress\ndata: {data}\n\n"


def _conflict(error: Exception) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


def _response_from(snapshot: ReviewedQuerySnapshot) -> ReviewedQueryResponse:
    evidence = snapshot.evidence
    plan = snapshot.plan
    candidate = snapshot.candidate
    validation = snapshot.validation
    approval = snapshot.session.approval
    result = snapshot.result
    result_summary = snapshot.result_summary
    return ReviewedQueryResponse(
        question=snapshot.question,
        parent_session_id=snapshot.parent_session_id,
        resolved_question=snapshot.resolved_question,
        presentation=snapshot.presentation,
        session=QuerySessionResponse(
            session_id=snapshot.session.session_id,
            workspace_id=snapshot.session.workspace_id,
            state=snapshot.session.state,
            candidate_revision=snapshot.session.candidate_revision,
        ),
        evidence=(
            EvidenceResponse(
                bundle_id=evidence.bundle_id,
                references=[
                    EvidenceReferenceResponse(
                        reference_id=reference.reference_id,
                        kind=reference.kind,
                        owner_id=reference.owner_id,
                        version=reference.version,
                        excerpt=reference.excerpt,
                        retrieval_reason=reference.retrieval_reason,
                    )
                    for reference in evidence.references
                ],
            )
            if evidence is not None
            else None
        ),
        plan=(
            QueryPlanResponse(
                plan_id=plan.plan_id,
                source_id=plan.source_id,
                catalog_version=plan.catalog_version,
                relation_names=list(plan.relation_names),
                relationship_ids=list(plan.relationship_ids),
                selected_fields=list(plan.selected_fields),
                unresolved_assumptions=list(plan.unresolved_assumptions),
            )
            if plan is not None
            else None
        ),
        candidate=(
            CandidateResponse(
                candidate_id=candidate.candidate_id,
                sql=candidate.sql,
                dialect=candidate.dialect,
                fingerprint=candidate.binding.candidate_fingerprint,
                source_id=candidate.binding.source_id,
                catalog_version=candidate.binding.catalog_version,
                semantic_version=candidate.binding.semantic_version,
                policy_version=candidate.binding.policy_version,
            )
            if candidate is not None
            else None
        ),
        validation=(
            ValidationResponse(
                disposition=validation.disposition,
                checks=list(validation.checks),
                warnings=list(validation.warnings),
            )
            if validation is not None
            else None
        ),
        approval=(
            ApprovalResponse(
                approval_id=approval.approval_id,
                status=approval.status,
                granted_at=approval.granted_at,
                consumed_at=approval.consumed_at,
            )
            if approval is not None
            else None
        ),
        result=(
            ResultResponse(
                columns=list(result.columns),
                rows=[list(row) for row in result.rows],
                is_truncated=result.is_truncated,
            )
            if result is not None
            else None
        ),
        result_summary=(
            ResultSummaryResponse(
                columns=list(result_summary.columns),
                row_count=result_summary.row_count,
                is_truncated=result_summary.is_truncated,
                display_summary=result_summary.display_summary,
                export_reference=result_summary.export_reference,
            )
            if result_summary is not None
            else None
        ),
    )


__all__ = ["router"]
