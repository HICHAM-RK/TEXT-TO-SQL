"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import partial
from typing import Any, cast
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.csv_model_planner import CsvModelPlanner
from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
from text_to_sql_api.adapters.in_memory_command_claims import InMemoryCommandClaimStore
from text_to_sql_api.adapters.in_memory_execution_claims import InMemoryExecutionClaimStore
from text_to_sql_api.adapters.in_memory_feedback import InMemoryFeedbackRepository
from text_to_sql_api.adapters.in_memory_progress import InMemoryProgressEventStore
from text_to_sql_api.adapters.in_memory_results import InMemoryResultStore
from text_to_sql_api.adapters.in_memory_reviewed_queries import (
    InMemoryReviewedQueryRepository,
)
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.adapters.postgres_audit import AuditConnectionFactory, PostgresAuditStore
from text_to_sql_api.adapters.postgres_command_claims import (
    CommandClaimConnectionFactory,
    PostgresCommandClaimStore,
)
from text_to_sql_api.adapters.postgres_csv_sources import (
    CsvSourceConnectionFactory,
    PostgresCsvSourceRepository,
    local_upload_path_resolver,
)
from text_to_sql_api.adapters.postgres_execution_claims import (
    ClaimConnectionFactory,
    PostgresExecutionClaimStore,
)
from text_to_sql_api.adapters.postgres_feedback import (
    FeedbackConnectionFactory,
    PostgresFeedbackRepository,
)
from text_to_sql_api.adapters.postgres_progress import (
    PostgresProgressEventStore,
    ProgressConnectionFactory,
)
from text_to_sql_api.adapters.postgres_reviewed_queries import (
    PostgresReviewedQueryRepository,
    ReviewedQueryConnectionFactory,
)
from text_to_sql_api.adapters.saved_insights import MemoryInsights, PostgresInsights
from text_to_sql_api.adapters.sqlglot_validation import SQLGlotValidatorFactory
from text_to_sql_api.api.routes import router
from text_to_sql_api.api.routes.ai_providers import LocalProviders
from text_to_sql_api.application.contracts import QueryLimits
from text_to_sql_api.application.csv_sources import CsvSourceRepository, CsvSourceService
from text_to_sql_api.application.feedback import FeedbackRepository, FeedbackService
from text_to_sql_api.application.ports import (
    AuditStore,
    CommandClaimStore,
    ExecutionClaimStore,
    ProgressEventStore,
)
from text_to_sql_api.application.reviewed_queries import (
    REVIEWED_POLICY_VERSION,
    ReviewedQueryRepository,
    ReviewedQueryService,
)
from text_to_sql_api.application.saved_insights import InsightRepository, InsightService
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import ValidationPolicy
from text_to_sql_api.telemetry import AllowlistedTelemetry, RequestTelemetryMiddleware


def create_app(
    settings: Settings | None = None,
    *,
    csv_source_service: CsvSourceService | None = None,
    reviewed_query_service: ReviewedQueryService | None = None,
    telemetry: AllowlistedTelemetry | None = None,
) -> FastAPI:
    """Create an application with explicit, testable configuration."""

    current_settings = settings or Settings()
    if current_settings.environment == "production" and current_settings.app_database_dsn is None:
        raise ValueError("Production requires TEXT_TO_SQL_APP_DATABASE_DSN")
    current_telemetry = telemetry or AllowlistedTelemetry(
        service_name=current_settings.app_name,
    )
    application_pool: AsyncConnectionPool[AsyncConnection[tuple[Any, ...]]] | None = None
    audit_store: AuditStore
    command_claim_store: CommandClaimStore
    execution_claim_store: ExecutionClaimStore
    progress_event_store: ProgressEventStore
    query_repository: ReviewedQueryRepository
    feedback_repository: FeedbackRepository
    insights: InsightRepository
    result_store = InMemoryResultStore()
    csv_file_store = LocalCsvFileStore(
        root=current_settings.csv_upload_root,
        max_file_bytes=current_settings.csv_max_file_bytes,
        max_rows=current_settings.csv_max_rows,
    )
    csv_source_repository: CsvSourceRepository | None = None
    if current_settings.app_database_dsn is None:
        audit_store = InMemoryAuditStore()
        command_claim_store = InMemoryCommandClaimStore()
        execution_claim_store = InMemoryExecutionClaimStore()
        progress_event_store = InMemoryProgressEventStore()
        query_repository = InMemoryReviewedQueryRepository()
        insights = MemoryInsights()
        feedback_repository = InMemoryFeedbackRepository()
    else:
        application_pool = AsyncConnectionPool(
            current_settings.app_database_dsn.get_secret_value(),
            min_size=1,
            max_size=10,
            open=False,
        )
        audit_store = PostgresAuditStore(
            connection_factory=cast(AuditConnectionFactory, application_pool.connection)
        )
        command_claim_store = PostgresCommandClaimStore(
            connection_factory=cast(CommandClaimConnectionFactory, application_pool.connection)
        )
        execution_claim_store = PostgresExecutionClaimStore(
            connection_factory=cast(ClaimConnectionFactory, application_pool.connection)
        )
        progress_event_store = PostgresProgressEventStore(
            connection_factory=cast(ProgressConnectionFactory, application_pool.connection)
        )
        query_repository = PostgresReviewedQueryRepository(
            connection_factory=cast(ReviewedQueryConnectionFactory, application_pool.connection)
        )
        insights = PostgresInsights(
            cast(ReviewedQueryConnectionFactory, application_pool.connection)
        )
        feedback_repository = PostgresFeedbackRepository(
            connection_factory=cast(FeedbackConnectionFactory, application_pool.connection)
        )
        csv_source_repository = PostgresCsvSourceRepository(
            connection_factory=cast(CsvSourceConnectionFactory, application_pool.connection),
            path_resolver=local_upload_path_resolver(csv_file_store),
        )
    current_csv_source_service = csv_source_service or CsvSourceService(
        file_store=csv_file_store,
        adapter_factory=partial(
            CsvDuckDBAdapter, memory_limit_mb=current_settings.duckdb_memory_limit_mb
        ),
        legacy_adapter_factory=partial(
            CsvDuckDBAdapter,
            memory_limit_mb=current_settings.duckdb_memory_limit_mb,
            legacy_inference=True,
        ),
        source_id_factory=lambda: uuid4().hex,
        catalog_version_factory=lambda: f"catalog-{uuid4().hex}",
        repository=csv_source_repository,
        audit_store=audit_store,
        audit_event_id_factory=lambda: uuid4().hex,
        clock=lambda: datetime.now(UTC),
    )
    owns_csv_source_service = csv_source_service is None
    model_provider = LocalProviders(current_settings)
    current_reviewed_query_service = reviewed_query_service or ReviewedQueryService(
        csv_sources=current_csv_source_service,
        model_planner=CsvModelPlanner(model_provider),
        validator_factory=SQLGlotValidatorFactory(
            policy=ValidationPolicy(version=REVIEWED_POLICY_VERSION)
        ),
        audit_store=audit_store,
        execution_claim_store=execution_claim_store,
        progress_event_store=progress_event_store,
        result_store=result_store,
        query_repository=query_repository,
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: uuid4().hex,
        clock=lambda: datetime.now(UTC),
        limits=QueryLimits(
            timeout_seconds=current_settings.query_timeout_seconds,
            max_rows=current_settings.query_max_rows,
        ),
        command_claim_store=command_claim_store,
    )
    feedback_service = FeedbackService(
        query_sessions=current_reviewed_query_service,
        repository=feedback_repository,
        audit_store=audit_store,
        feedback_id_factory=lambda: uuid4().hex,
        review_id_factory=lambda: uuid4().hex,
        clock=lambda: datetime.now(UTC),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if application_pool is not None:
            await application_pool.open(wait=True)
        try:
            if owns_csv_source_service:
                await current_csv_source_service.restore()
            await current_reviewed_query_service.reconcile_unresolved_commands()
            await current_reviewed_query_service.reconcile_unresolved_executions()
            await feedback_service.reconcile_unaudited_feedback()
            yield
        finally:
            if owns_csv_source_service:
                await current_csv_source_service.close()
            if application_pool is not None:
                await application_pool.close()

    application = FastAPI(
        title=current_settings.app_name,
        version=current_settings.app_version,
        lifespan=lifespan,
    )
    application.state.settings = current_settings
    application.state.csv_source_service = current_csv_source_service
    application.state.ai_providers = model_provider
    application.state.reviewed_query_service = current_reviewed_query_service
    application.state.audit_store = audit_store
    application.state.command_claim_store = command_claim_store
    application.state.execution_claim_store = execution_claim_store
    application.state.progress_event_store = progress_event_store
    application.state.insights = InsightService(insights, current_reviewed_query_service)
    application.state.query_repository = query_repository
    application.state.result_store = result_store
    application.state.feedback_repository = feedback_repository
    application.state.csv_source_repository = csv_source_repository
    application.state.feedback_service = feedback_service
    application.state.telemetry = current_telemetry
    application.state.application_pool = application_pool
    application.add_middleware(
        CORSMiddleware,
        allow_origins=current_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=[
            "Content-Type",
            "Idempotency-Key",
            "Last-Event-ID",
            "X-Filename",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID"],
    )
    application.add_middleware(RequestTelemetryMiddleware, telemetry=current_telemetry)
    application.include_router(router, prefix=current_settings.api_prefix)
    return application


app = create_app()
