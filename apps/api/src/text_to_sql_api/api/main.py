"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
from text_to_sql_api.adapters.in_memory_execution_claims import InMemoryExecutionClaimStore
from text_to_sql_api.adapters.in_memory_progress import InMemoryProgressEventStore
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.adapters.sqlglot_validation import SQLGlotValidatorFactory
from text_to_sql_api.api.routes import router
from text_to_sql_api.application.contracts import QueryLimits
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.reviewed_queries import (
    REVIEWED_POLICY_VERSION,
    ReviewedQueryService,
)
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import ValidationPolicy


def create_app(
    settings: Settings | None = None,
    *,
    csv_source_service: CsvSourceService | None = None,
    reviewed_query_service: ReviewedQueryService | None = None,
) -> FastAPI:
    """Create an application with explicit, testable configuration."""

    current_settings = settings or Settings()
    audit_store = InMemoryAuditStore()
    current_csv_source_service = csv_source_service or CsvSourceService(
        file_store=LocalCsvFileStore(
            root=current_settings.csv_upload_root,
            max_file_bytes=current_settings.csv_max_file_bytes,
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: uuid4().hex,
        catalog_version_factory=lambda: f"catalog-{uuid4().hex}",
        audit_store=audit_store,
        audit_event_id_factory=lambda: uuid4().hex,
        clock=lambda: datetime.now(UTC),
    )
    owns_csv_source_service = csv_source_service is None
    current_reviewed_query_service = reviewed_query_service or ReviewedQueryService(
        csv_sources=current_csv_source_service,
        validator_factory=SQLGlotValidatorFactory(
            policy=ValidationPolicy(version=REVIEWED_POLICY_VERSION)
        ),
        audit_store=audit_store,
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: uuid4().hex,
        clock=lambda: datetime.now(UTC),
        limits=QueryLimits(
            timeout_seconds=current_settings.query_timeout_seconds,
            max_rows=current_settings.query_max_rows,
        ),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if owns_csv_source_service:
            await current_csv_source_service.close()

    application = FastAPI(
        title=current_settings.app_name,
        version=current_settings.app_version,
        lifespan=lifespan,
    )
    application.state.settings = current_settings
    application.state.csv_source_service = current_csv_source_service
    application.state.reviewed_query_service = current_reviewed_query_service
    application.state.audit_store = audit_store
    application.add_middleware(
        CORSMiddleware,
        allow_origins=current_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key", "Last-Event-ID", "X-Filename"],
    )
    application.include_router(router, prefix=current_settings.api_prefix)
    return application


app = create_app()
