"""Source-bound SQL Studio commands. Only standard sessions can execute."""

from hashlib import sha256
from typing import Literal, cast

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from text_to_sql_api.adapters.csv_model_planner import model_schema
from text_to_sql_api.adapters.http_models import ProviderError
from text_to_sql_api.adapters.studio_sql import local_edit, manual_artifact, read_statement
from text_to_sql_api.api.local_ai import require_local_ai
from text_to_sql_api.api.routes.reviewed_queries import (
    IdempotencyKeyHeader,
    ReviewedQueryResponse,
    _response_from,
)
from text_to_sql_api.application.contracts import ModelTask
from text_to_sql_api.application.csv_questions import ClarifyQuestion
from text_to_sql_api.application.csv_sources import ActiveCsvSource, CsvSourceService
from text_to_sql_api.application.errors import (
    ConcurrentSessionUpdateError,
    IdempotencyConflictError,
    IdempotencyInProgressError,
)
from text_to_sql_api.application.ports import ModelProvider
from text_to_sql_api.application.reviewed_queries import ReviewedQueryService, reviewed_artifact
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import DomainError, EvidenceBundle, EvidenceKind, EvidenceReference

router = APIRouter(prefix="/sources/{source_id}/studio", tags=["studio"])


class Draft(BaseModel):
    workspace_id: str
    catalog_version: str
    sql: str = Field(max_length=32000)


class Assistance(Draft):
    action: Literal["generate", "explain", "modify", "fix", "optimize"]
    prompt: str = Field(max_length=1500)
    use_model: bool = False


class Suggestion(BaseModel):
    sql: str = Field(max_length=32000)
    explanation: str = Field(max_length=2000)


class Review(BaseModel):
    query: ReviewedQueryResponse
    max_rows: int
    timeout_seconds: float


def active(request: Request, source_id: str, draft: Draft) -> ActiveCsvSource:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        source = service.resolve_active(workspace_id=draft.workspace_id, source_id=source_id)
    except (DomainError, LookupError):
        raise HTTPException(404, "Select an approved source.") from None
    if source.snapshot.catalog.version != draft.catalog_version:
        raise HTTPException(409, "Catalog changed. Reopen the source.")
    return source


@router.post("/validate")
async def validate(
    source_id: str, draft: Draft, request: Request, idempotency_key: IdempotencyKeyHeader
) -> Review:
    catalog = active(request, source_id, draft).snapshot.catalog
    settings = cast(Settings, request.app.state.settings)
    service = cast(ReviewedQueryService, request.app.state.reviewed_query_service)
    try:
        artifact = manual_artifact(draft.sql, catalog)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    digest = sha256((catalog.version + "\0" + draft.sql).encode()).hexdigest()
    try:
        snapshot = await service.start(
            workspace_id=draft.workspace_id,
            source_id=source_id,
            question=f"SQL Studio · {digest}",
            manual=artifact,
            idempotency_key=idempotency_key,
        )
    except (
        DomainError,
        LookupError,
        ConcurrentSessionUpdateError,
        IdempotencyConflictError,
        IdempotencyInProgressError,
    ):
        raise HTTPException(
            409, "Review the source, field permissions and approved relationships."
        ) from None
    except (ValueError, RecursionError):
        raise HTTPException(422, "The query could not be validated.") from None
    return Review(
        query=_response_from(snapshot),
        max_rows=settings.query_max_rows,
        timeout_seconds=settings.query_timeout_seconds,
    )


async def model_suggestion(
    provider: ModelProvider, command: Assistance, source: ActiveCsvSource
) -> Suggestion:
    catalog = source.snapshot.catalog
    schema = model_schema(source)
    evidence = EvidenceBundle(
        bundle_id="studio",
        workspace_id=command.workspace_id,
        references=(
            EvidenceReference(
                reference_id="schema",
                kind=EvidenceKind.CATALOG,
                owner_id=catalog.source_id,
                version=catalog.version,
                excerpt=schema,
                retrieval_reason="Active CSV schema",
                relevance_score=1.0,
            ),
        ),
    )
    task = ModelTask(
        task_name="studio_" + command.action,
        input_text=f"{command.action}: {command.prompt}\nCurrent DuckDB SQL: {command.sql}",
        evidence=evidence,
        output_contract="Return a read-only DuckDB SELECT or empty SQL. Explain briefly.",
        output_type=Suggestion,
    )
    response = await provider.complete(task)
    return Suggestion.model_validate_json(response.content)


@router.post("/assist")
async def assist(source_id: str, command: Assistance, request: Request) -> Suggestion:
    source = active(request, source_id, command)
    catalog = source.snapshot.catalog
    if command.use_model:
        require_local_ai(request, cast(Settings, request.app.state.settings))
        model = cast(ModelProvider | None, request.app.state.ai_providers)
        if not model:
            raise HTTPException(503, "Connect an AI provider to start analyzing your data.")
        try:
            suggestion = await model_suggestion(model, command, source)
            if suggestion.sql:
                read_statement(suggestion.sql)
            return suggestion
        except (ProviderError, ClarifyQuestion) as error:
            raise HTTPException(502, str(error)) from None
        except Exception:
            raise HTTPException(
                502,
                "The assistant could not provide a read-only suggestion. Retry or use local tools.",
            ) from None
    if command.action == "generate":
        try:
            artifact = reviewed_artifact(command.prompt, source)
        except ClarifyQuestion as error:
            raise HTTPException(422, str(error)) from None
        if not artifact:
            raise HTTPException(
                422, "Choose a reviewed question for this schema or configure an AI provider."
            )
        return Suggestion(
            sql=artifact.sql,
            explanation="Based on the approved CSV catalog"
            if artifact.owner_id == "catalog-aggregate"
            else "Reviewed CSV template",
        )
    try:
        sql, explanation = local_edit(command.action, command.prompt, command.sql, catalog)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    return Suggestion(sql=sql, explanation=explanation)
