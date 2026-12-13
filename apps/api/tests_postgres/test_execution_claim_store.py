"""Real PostgreSQL contract tests for durable execution claims."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import httpx
import psycopg
import pytest
from pydantic import SecretStr

from text_to_sql_api.adapters.postgres_audit import (
    AsyncAuditConnection,
    AuditConnectionFactory,
    PostgresAuditStore,
)
from text_to_sql_api.adapters.postgres_command_claims import (
    AsyncCommandClaimConnection,
    CommandClaimConnectionFactory,
    PostgresCommandClaimStore,
)
from text_to_sql_api.adapters.postgres_csv_sources import PostgresCsvSourceRepository
from text_to_sql_api.adapters.postgres_execution_claims import (
    AsyncClaimConnection,
    ClaimConnectionFactory,
    PostgresExecutionClaimStore,
)
from text_to_sql_api.adapters.postgres_feedback import (
    AsyncFeedbackConnection,
    FeedbackConnectionFactory,
    PostgresFeedbackRepository,
)
from text_to_sql_api.adapters.postgres_progress import (
    AsyncProgressConnection,
    PostgresProgressEventStore,
    ProgressConnectionFactory,
)
from text_to_sql_api.adapters.postgres_reviewed_queries import (
    AsyncReviewedQueryConnection,
    PostgresReviewedQueryRepository,
    ReviewedQueryConnectionFactory,
)
from text_to_sql_api.api.main import create_app
from text_to_sql_api.application.contracts import (
    CommandClaim,
    CommandClaimStatus,
    ExecutionClaim,
    ExecutionClaimStatus,
    ProgressEventDraft,
    ProgressStage,
    ProgressStatus,
    QueryResult,
)
from text_to_sql_api.application.errors import (
    ConcurrentSessionUpdateError,
    FeedbackIdempotencyConflictError,
    IdempotencyConflictError,
)
from text_to_sql_api.application.feedback import FeedbackSubmission
from text_to_sql_api.application.reviewed_queries import ReviewedQuerySnapshot
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import (
    Approval,
    ApprovalStatus,
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    DuplicateAuditEventError,
    EvidenceBundle,
    EvidenceKind,
    EvidenceReference,
    Feedback,
    FeedbackRating,
    OutOfOrderAuditEventError,
    QueryPlan,
    QueryResultSummary,
    QuerySession,
    QuerySessionState,
    ReviewCandidate,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_PATH = REPOSITORY_ROOT / "infra/postgres/migrations/001-stage6-application-metadata.sql"


def _dsn() -> str:
    value = os.environ.get("TEXT_TO_SQL_TEST_APP_DSN")
    if value is None:
        raise RuntimeError("TEXT_TO_SQL_TEST_APP_DSN is required for PostgreSQL contract tests")
    return value


def _connection_factory() -> ClaimConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncClaimConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncClaimConnection, connection)

    return factory


def _command_connection_factory() -> CommandClaimConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncCommandClaimConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncCommandClaimConnection, connection)

    return factory


def _audit_connection_factory() -> AuditConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncAuditConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncAuditConnection, connection)

    return factory


def _progress_connection_factory() -> ProgressConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncProgressConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncProgressConnection, connection)

    return factory


def _reviewed_query_connection_factory() -> ReviewedQueryConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncReviewedQueryConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncReviewedQueryConnection, connection)

    return factory


def _feedback_connection_factory() -> FeedbackConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncFeedbackConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncFeedbackConnection, connection)

    return factory


async def _reset_database() -> None:
    migration_sql = MIGRATION_PATH.read_text(encoding="utf-8")
    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        await connection.execute("CREATE SCHEMA IF NOT EXISTS app_metadata")
        await connection.execute(migration_sql)
        await connection.execute(
            "TRUNCATE app_metadata.review_candidates, app_metadata.feedback, "
            "app_metadata.query_sessions, app_metadata.csv_sources, "
            "app_metadata.command_claims, app_metadata.execution_claims, "
            "app_metadata.audit_events, app_metadata.progress_events RESTART IDENTITY"
        )


def _claim(*, key_hash: str, request_fingerprint: str, session_id: str) -> ExecutionClaim:
    now = datetime(2026, 11, 28, 10, tzinfo=UTC)
    return ExecutionClaim(
        workspace_id="workspace-1",
        key_hash=key_hash,
        request_fingerprint=request_fingerprint,
        session_id=session_id,
        status=ExecutionClaimStatus.IN_FLIGHT,
        created_at=now,
        updated_at=now,
    )


def _audit_event(
    *,
    event_id: str,
    workspace_id: str = "workspace-1",
    occurred_at: datetime | None = None,
) -> AuditEvent:
    return AuditEvent(
        event_id=event_id,
        session_id="session-audit",
        workspace_id=workspace_id,
        actor_type=AuditActorType.SYSTEM,
        kind=AuditEventKind.VALIDATION_COMPLETED,
        occurred_at=occurred_at or datetime(2026, 11, 28, 11, tzinfo=UTC),
        source_id="source-1",
        candidate_fingerprint="e" * 64,
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        execution_id=None,
        status="passed",
    )


def _reviewed_snapshot() -> ReviewedQuerySnapshot:
    candidate = SQLCandidate.create(
        candidate_id="candidate-pg-1",
        sql="SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region",
        dialect="duckdb",
        source_id="source-pg",
        catalog_version="catalog-pg-v1",
        semantic_version="semantic-pg-v1",
        policy_version="policy-pg-v1",
        evidence_bundle_id="evidence-pg-1",
        query_plan_id="plan-pg-1",
        author=SQLCandidateAuthor.USER,
    )
    validation = ValidationReport.passed_for(candidate, checks=("read_only", "bounded"))
    approval = Approval.grant(
        approval_id="approval-pg-1",
        candidate=candidate,
        validation=validation,
        granted_at=datetime(2026, 11, 28, 13, tzinfo=UTC),
    )
    consumed = replace(
        approval,
        status=ApprovalStatus.CONSUMED,
        consumed_at=datetime(2026, 11, 28, 13, 1, tzinfo=UTC),
    )
    return ReviewedQuerySnapshot(
        source_id="source-pg",
        question="What is net revenue by region?",
        session=QuerySession(
            session_id="session-pg",
            workspace_id="workspace-pg",
            state=QuerySessionState.SUCCEEDED,
            candidate_revision=1,
            candidate_binding=candidate.binding,
            validation=validation,
            approval=consumed,
        ),
        evidence=EvidenceBundle(
            bundle_id="evidence-pg-1",
            workspace_id="workspace-pg",
            references=(
                EvidenceReference(
                    reference_id="catalog-pg-ref",
                    kind=EvidenceKind.CATALOG,
                    owner_id="source-pg",
                    version="catalog-pg-v1",
                    excerpt="uploaded_data(region, net_revenue)",
                    retrieval_reason="Ground the query plan",
                    relevance_score=1.0,
                ),
            ),
        ),
        plan=QueryPlan(
            plan_id="plan-pg-1",
            source_id="source-pg",
            catalog_version="catalog-pg-v1",
            relation_names=("uploaded_data",),
            relationship_ids=(),
            selected_fields=("uploaded_data.region", "uploaded_data.net_revenue"),
            unresolved_assumptions=(),
        ),
        candidate=candidate,
        validation=validation,
        result=QueryResult(
            columns=("region", "net_revenue"),
            rows=(("PRIVATE-POSTGRES-ROW", 500),),
            is_truncated=False,
        ),
        result_summary=QueryResultSummary(
            columns=("region", "net_revenue"),
            row_count=1,
            is_truncated=False,
            display_summary="Returned 1 row across 2 columns",
        ),
    )


def _feedback_submission() -> FeedbackSubmission:
    feedback = Feedback(
        feedback_id="feedback-pg",
        session_id="session-pg",
        rating=FeedbackRating.NEEDS_CORRECTION,
        corrected_meaning="Use recognized revenue after refunds",
        corrected_sql="SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region",
    )
    return FeedbackSubmission(
        workspace_id="workspace-pg",
        feedback=feedback,
        review_candidate=ReviewCandidate.from_feedback(
            review_id="review-pg",
            feedback=feedback,
        ),
        created_at=datetime(2026, 11, 28, 14, tzinfo=UTC),
        created=True,
        binding=cast(SQLCandidate, _reviewed_snapshot().candidate).binding,
    )


@pytest.mark.anyio
async def test_command_claim_is_atomic_replayable_and_payload_bound() -> None:
    await _reset_database()
    first_store = PostgresCommandClaimStore(connection_factory=_command_connection_factory())
    second_store = PostgresCommandClaimStore(connection_factory=_command_connection_factory())
    now = datetime(2026, 11, 29, 9, tzinfo=UTC)
    proposed = CommandClaim(
        workspace_id="workspace-command",
        key_hash="1" * 64,
        request_fingerprint="2" * 64,
        command_kind="start",
        session_id="session-command",
        status=CommandClaimStatus.IN_FLIGHT,
        created_at=now,
        updated_at=now,
    )

    first, second = await asyncio.gather(
        first_store.claim(proposed),
        second_store.claim(proposed),
    )
    assert sorted((first.acquired, second.acquired)) == [False, True]

    completed = await first_store.complete(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        completed_at=now + timedelta(seconds=1),
    )
    replayed = await second_store.claim(proposed)

    assert completed.status is CommandClaimStatus.COMPLETED
    assert replayed.claim == completed
    assert replayed.acquired is False
    conflicting = replace(proposed, request_fingerprint="3" * 64)
    conflict = await second_store.claim(conflicting)
    assert conflict.acquired is False
    assert conflict.claim.request_fingerprint == proposed.request_fingerprint

    unresolved = replace(
        proposed,
        key_hash="4" * 64,
        request_fingerprint="5" * 64,
        session_id="session-unknown",
    )
    assert (await first_store.claim(unresolved)).acquired is True
    assert await second_store.list_unresolved() == (unresolved,)
    unknown = await second_store.mark_unknown(
        workspace_id=unresolved.workspace_id,
        key_hash=unresolved.key_hash,
        request_fingerprint=unresolved.request_fingerprint,
        reconciled_at=now + timedelta(seconds=2),
    )
    assert unknown.status is CommandClaimStatus.UNKNOWN
    assert await first_store.list_unresolved() == ()


@pytest.mark.anyio
async def test_claim_is_atomic_across_connections_and_final_outcomes_are_idempotent() -> None:
    await _reset_database()
    first_store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    second_store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="a" * 64,
        request_fingerprint="b" * 64,
        session_id="session-1",
    )

    first, second = await asyncio.gather(
        first_store.claim(proposed),
        second_store.claim(proposed),
    )

    assert sorted((first.acquired, second.acquired)) == [False, True]
    assert first.claim == proposed
    assert second.claim == proposed

    completed_at = proposed.created_at + timedelta(seconds=1)
    completed = await first_store.complete(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-1",
        completed_at=completed_at,
    )
    replayed_completion = await second_store.complete(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-1",
        completed_at=completed_at,
    )
    replayed_claim = await second_store.claim(proposed)

    assert completed.status is ExecutionClaimStatus.COMPLETED
    assert completed.execution_id == "execution-1"
    assert replayed_completion == completed
    assert replayed_claim.claim == completed
    assert replayed_claim.acquired is False

    with pytest.raises(IdempotencyConflictError):
        await first_store.reject(
            workspace_id=proposed.workspace_id,
            key_hash=proposed.key_hash,
            request_fingerprint=proposed.request_fingerprint,
            rejection_type="InvalidTransitionError",
            rejection_message="Query Session is not ready for execution",
            rejected_at=completed_at,
        )


@pytest.mark.anyio
async def test_rejected_claim_is_replayable_and_raw_key_material_is_not_stored() -> None:
    await _reset_database()
    store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="c" * 64,
        request_fingerprint="d" * 64,
        session_id="session-rejected",
    )
    await store.claim(proposed)

    rejected = await store.reject(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        rejection_type="InvalidTransitionError",
        rejection_message="Query Session is not ready for execution",
        rejected_at=proposed.created_at + timedelta(seconds=1),
    )
    replayed = await store.claim(proposed)

    assert rejected.status is ExecutionClaimStatus.REJECTED
    assert rejected.rejection_type == "InvalidTransitionError"
    assert replayed.claim == rejected
    assert replayed.acquired is False

    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        cursor = await connection.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'app_metadata' AND table_name = 'execution_claims'"
        )
        columns = {row[0] for row in await cursor.fetchall()}
    assert "idempotency_key" not in columns
    assert "key_hash" in columns


@pytest.mark.anyio
async def test_interrupted_attempt_is_listed_and_finalized_as_unknown() -> None:
    await _reset_database()
    store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="9" * 64,
        request_fingerprint="8" * 64,
        session_id="session-unknown",
    )
    await store.claim(proposed)
    attempted = await store.mark_attempted(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-unknown",
        attempted_at=proposed.created_at + timedelta(seconds=1),
    )

    assert attempted.execution_id == "execution-unknown"
    assert await store.list_unresolved() == (attempted,)

    reconciled = await store.mark_unknown(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-unknown",
        reconciled_at=proposed.created_at + timedelta(seconds=2),
    )
    replayed = await store.claim(proposed)

    assert reconciled.status is ExecutionClaimStatus.UNKNOWN
    assert reconciled.execution_id == "execution-unknown"
    assert await store.list_unresolved() == ()
    assert replayed.claim == reconciled
    assert replayed.acquired is False


@pytest.mark.anyio
async def test_application_startup_reconciles_interrupted_execution_audit(
    tmp_path: Path,
) -> None:
    await _reset_database()
    query_repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )
    base = _reviewed_snapshot()
    interrupted_snapshot = replace(
        base,
        session=replace(base.session, state=QuerySessionState.EXECUTING),
        result=None,
        result_summary=None,
    )
    await query_repository.create(
        interrupted_snapshot,
        created_at=datetime(2026, 11, 29, 15, tzinfo=UTC),
    )
    claim_store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="7" * 64,
        request_fingerprint="6" * 64,
        session_id="session-pg",
    )
    proposed = replace(proposed, workspace_id="workspace-pg")
    await claim_store.claim(proposed)
    await claim_store.mark_attempted(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-restart-unknown",
        attempted_at=proposed.created_at + timedelta(seconds=1),
    )

    app = create_app(
        Settings(
            environment="test",
            app_database_dsn=SecretStr(_dsn()),
            csv_upload_root=tmp_path / "uploads",
        )
    )
    async with app.router.lifespan_context(app):
        replayed = await claim_store.claim(proposed)
        trail = await app.state.audit_store.read(
            workspace_id="workspace-pg",
            session_id="session-pg",
        )

    assert replayed.claim.status is ExecutionClaimStatus.UNKNOWN
    assert tuple(event.kind for event in trail.events) == (
        AuditEventKind.EXECUTION_ATTEMPTED,
        AuditEventKind.EXECUTION_OUTCOME_UNKNOWN,
    )
    assert all(event.execution_id == "execution-restart-unknown" for event in trail.events)


@pytest.mark.anyio
async def test_audit_store_is_append_only_ordered_and_workspace_scoped() -> None:
    await _reset_database()
    store = PostgresAuditStore(connection_factory=_audit_connection_factory())
    first = _audit_event(event_id="event-1")
    second = _audit_event(
        event_id="event-2",
        occurred_at=first.occurred_at + timedelta(seconds=1),
    )
    other_workspace = _audit_event(
        event_id="event-other-workspace",
        workspace_id="workspace-2",
    )

    await store.append(first)
    await store.append(second)
    await store.append(other_workspace)

    trail = await store.read(workspace_id="workspace-1", session_id="session-audit")
    isolated = await store.read(workspace_id="workspace-2", session_id="session-audit")

    assert trail.events == (first, second)
    assert isolated.events == (other_workspace,)

    with pytest.raises(DuplicateAuditEventError):
        await store.append(first)
    with pytest.raises(OutOfOrderAuditEventError):
        await store.append(
            _audit_event(
                event_id="event-too-old",
                occurred_at=first.occurred_at - timedelta(seconds=1),
            )
        )


@pytest.mark.anyio
async def test_progress_store_replays_ordered_workspace_scoped_suffixes() -> None:
    await _reset_database()
    store = PostgresProgressEventStore(connection_factory=_progress_connection_factory())
    now = datetime(2026, 11, 28, 12, tzinfo=UTC)
    first = await store.append(
        ProgressEventDraft(
            workspace_id="workspace-1",
            session_id="session-progress",
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.STARTED,
            display_message="Understanding the question",
            occurred_at=now,
        )
    )
    second = await store.append(
        ProgressEventDraft(
            workspace_id="workspace-1",
            session_id="session-progress",
            stage=ProgressStage.RETRIEVE,
            status=ProgressStatus.COMPLETED,
            display_message="Evidence retrieved",
            occurred_at=now + timedelta(seconds=1),
            artifact_reference="evidence:bundle-1",
        )
    )
    await store.append(
        ProgressEventDraft(
            workspace_id="workspace-2",
            session_id="session-progress",
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.COMPLETED,
            display_message="Question understood",
            occurred_at=now,
        )
    )

    all_events = await store.read_after(
        workspace_id="workspace-1",
        session_id="session-progress",
        after_event_id=None,
        limit=100,
    )
    resumed = await store.read_after(
        workspace_id="workspace-1",
        session_id="session-progress",
        after_event_id=first.event_id,
        limit=100,
    )

    assert all_events == (first, second)
    assert resumed == (second,)
    assert first.event_id < second.event_id
    assert "row" not in first.display_message.casefold()

    with pytest.raises(ValueError, match="between"):
        await store.read_after(
            workspace_id="workspace-1",
            session_id="session-progress",
            after_event_id=None,
            limit=101,
        )


@pytest.mark.anyio
async def test_query_session_survives_repository_restart_without_storing_rows() -> None:
    await _reset_database()
    snapshot = _reviewed_snapshot()
    now = datetime(2026, 11, 28, 13, tzinfo=UTC)
    first_repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )

    created = await first_repository.create(snapshot, created_at=now)
    second_repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )
    restored = await second_repository.get(
        workspace_id="workspace-pg",
        session_id="session-pg",
    )

    assert created.version == 1
    assert restored is not None
    assert restored.snapshot == replace(snapshot, result=None)
    assert (
        await second_repository.get(workspace_id="workspace-other", session_id="session-pg") is None
    )
    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        cursor = await connection.execute(
            "SELECT snapshot::text FROM app_metadata.query_sessions WHERE session_id = %s",
            ("session-pg",),
        )
        row = await cursor.fetchone()
    assert row is not None
    serialized = cast(str, row[0])
    assert "PRIVATE-POSTGRES-ROW" not in serialized
    assert '"result"' not in serialized
    assert '"rows"' not in serialized


@pytest.mark.anyio
async def test_query_session_save_rejects_stale_and_missing_versions() -> None:
    await _reset_database()
    snapshot = _reviewed_snapshot()
    now = datetime(2026, 11, 28, 13, tzinfo=UTC)
    first_repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )
    second_repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )
    created = await first_repository.create(snapshot, created_at=now)

    saved = await first_repository.save(
        snapshot,
        expected_version=created.version,
        updated_at=now + timedelta(seconds=1),
    )

    assert saved.version == 2
    with pytest.raises(ConcurrentSessionUpdateError, match="concurrently"):
        await second_repository.save(
            snapshot,
            expected_version=created.version,
            updated_at=now + timedelta(seconds=2),
        )
    missing = replace(
        snapshot,
        session=replace(snapshot.session, session_id="missing-session"),
    )
    with pytest.raises(LookupError, match="not found"):
        await first_repository.save(
            missing,
            expected_version=1,
            updated_at=now,
        )


@pytest.mark.anyio
async def test_feedback_is_idempotent_durable_and_pending_reviews_are_workspace_scoped() -> None:
    await _reset_database()
    first_repository = PostgresFeedbackRepository(connection_factory=_feedback_connection_factory())
    second_repository = PostgresFeedbackRepository(
        connection_factory=_feedback_connection_factory()
    )
    submission = _feedback_submission()

    first, replay = await asyncio.gather(
        first_repository.submit(
            submission,
            key_hash="f" * 64,
            request_fingerprint="e" * 64,
        ),
        second_repository.submit(
            submission,
            key_hash="f" * 64,
            request_fingerprint="e" * 64,
        ),
    )

    assert sorted((first.created, replay.created)) == [False, True]
    assert first.audit_recorded is False
    assert replay.audit_recorded is False
    assert await second_repository.list_unaudited() == (replace(first, created=False),)
    assert first.feedback == replay.feedback
    restarted_repository = PostgresFeedbackRepository(
        connection_factory=_feedback_connection_factory()
    )
    assert await restarted_repository.list_pending(workspace_id="workspace-pg") == (
        submission.review_candidate,
    )
    assert await restarted_repository.list_pending(workspace_id="workspace-other") == ()
    await restarted_repository.mark_audited(
        workspace_id="workspace-pg",
        feedback_id="feedback-pg",
    )
    assert await restarted_repository.list_unaudited() == ()
    audited = await restarted_repository.submit(
        submission,
        key_hash="f" * 64,
        request_fingerprint="e" * 64,
    )
    assert audited.audit_recorded is True
    assert audited.binding == submission.binding
    with pytest.raises(FeedbackIdempotencyConflictError, match="different feedback"):
        await restarted_repository.submit(
            submission,
            key_hash="f" * 64,
            request_fingerprint="d" * 64,
        )
    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        cursor = await connection.execute(
            "SELECT status FROM app_metadata.review_candidates WHERE review_id = %s",
            ("review-pg",),
        )
        row = await cursor.fetchone()
        columns_cursor = await connection.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'app_metadata' AND table_name = 'feedback'"
        )
        columns = {column[0] for column in await columns_cursor.fetchall()}
    assert row == ("pending",)
    assert "idempotency_key" not in columns
    assert "key_hash" in columns


@pytest.mark.anyio
async def test_csv_session_restores_after_restart_and_executes_without_reupload(
    tmp_path: Path,
) -> None:
    await _reset_database()
    settings = Settings(
        environment="test",
        app_database_dsn=SecretStr(_dsn()),
        csv_upload_root=tmp_path / "uploads",
        csv_max_file_bytes=1024,
    )
    first_app = create_app(settings)

    async with first_app.router.lifespan_context(first_app):
        transport = httpx.ASGITransport(app=first_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            upload = await client.post(
                "/api/v1/workspaces/workspace-restart/sources/csv",
                content=b"region,net_revenue\nNorth,1250.00\nSouth,980.50\n",
                headers={"content-type": "text/csv", "x-filename": "sales.csv"},
            )
            assert upload.status_code == 201
            source_id = upload.json()["source"]["source_id"]
            catalog_version = upload.json()["catalog"]["version"]
            collection = f"/api/v1/workspaces/workspace-restart/sources/{source_id}"
            table_id = upload.json()["files"][0]["table_id"]
            replacement = await client.post(
                f"{collection}/tables/{table_id}/replacement/csv",
                params={"version": catalog_version},
                content="region;net_revenue\nNorth;1250.00\nSouth;980.50\n".encode("utf-16"),
                headers={"content-type": "text/csv", "x-filename": "revised-sales.csv"},
            )
            assert replacement.is_success
            catalog_version = replacement.json()["catalog"]["version"]
            revised_file = replacement.json()["files"][0]
            assert revised_file["table_id"] == table_id
            assert revised_file["upload_id"] != upload.json()["files"][0]["upload_id"]
            assert revised_file["row_count"] == 2
            assert revised_file["delimiter"] == ";"
            assert revised_file["input_encoding"] == "utf-16"
            review = await client.post(
                f"/api/v1/sources/{source_id}/catalog/review",
                json={
                    "workspace_id": "workspace-restart",
                    "catalog_version": catalog_version,
                },
            )
            assert review.status_code == 200
            started = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-restart",
                    "source_id": source_id,
                    "question": "What is net revenue by region?",
                },
                headers={"Idempotency-Key": "restart-start"},
            )
            assert started.status_code == 201
            session_id = started.json()["session"]["session_id"]
            approval = await client.post(
                f"/api/v1/query-sessions/{session_id}/approvals",
                json={"workspace_id": "workspace-restart"},
                headers={"Idempotency-Key": "restart-approval"},
            )
            assert approval.status_code == 200

    restarted_app = create_app(settings)
    assert isinstance(restarted_app.state.csv_source_repository, PostgresCsvSourceRepository)
    async with restarted_app.router.lifespan_context(restarted_app):
        transport = httpx.ASGITransport(app=restarted_app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            index = await client.get("/api/v1/workspaces/workspace-restart/sources")
            assert index.is_success
            restored = next(
                item for item in index.json() if item["source"]["source_id"] == source_id
            )
            assert restored["files"] == [revised_file]
            assert restored["catalog"]["version"] == catalog_version
            execution = await client.post(
                f"/api/v1/query-sessions/{session_id}/executions",
                json={"workspace_id": "workspace-restart"},
                headers={"Idempotency-Key": "restart-execution"},
            )

            chart = {
                "kind": "line",
                "category": 0,
                "measure": 1,
                "offset": 0,
                "sort_column": 1,
                "descending": True,
            }
            view_path = f"/api/v1/workspaces/workspace-restart/history/{session_id}/presentation"
            assert (
                await client.put(view_path, params={"revision": 99}, json=chart)
            ).status_code == 409
            assert (
                await client.put(view_path, params={"revision": 1}, json=chart)
            ).status_code == 204

            insight_path = "/api/v1/workspaces/workspace-restart/insights"
            ident = "14c130cf-901e-4e31-ac2c-98fbc7c1560e"
            saved = await client.post(
                insight_path,
                json={
                    "insight_id": ident,
                    "session": session_id,
                    "title": "Saved regions",
                    "retain_preview": True,
                },
            )
            assert saved.status_code == 200
            assert saved.json()["record"]["points"] == [["North", 1250], ["South", 980.5]]

    assert execution.status_code == 200
    assert execution.json()["session"]["state"] == "succeeded"
    assert execution.json()["result"]["rows"] == [
        ["North", 1250.0],
        ["South", 980.5],
    ]
    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        cursor = await connection.execute(
            "SELECT snapshot::text FROM app_metadata.csv_sources WHERE source_id = %s",
            (source_id,),
        )
        row = await cursor.fetchone()
    assert row is not None
    assert "1250.00" not in row[0]
    assert str(tmp_path) not in row[0]

    history_path = "/api/v1/workspaces/workspace-restart/history"
    restored = create_app(settings)
    async with (
        restored.router.lifespan_context(restored),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=restored), base_url="http://test"
        ) as client,
    ):
        history = (await client.get(history_path)).json()
        assert history["succeeded"] == 1
        assert history["items"][0]["session_id"] == session_id
        assert history["items"][0]["duration_ms"] is not None
        expired = await client.get(
            f"/api/v1/query-sessions/{session_id}/results",
            params={"workspace_id": "workspace-restart"},
        )
        assert expired.status_code == 409
        assert (await client.delete(f"{history_path}/{session_id}")).status_code == 204
    archived = create_app(settings)
    async with (
        archived.router.lifespan_context(archived),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=archived), base_url="http://test"
        ) as client,
    ):
        insight_url = insight_path + "/" + ident
        insight = (await client.get(insight_url)).json()
        assert insight["preview"] == [["North", 1250], ["South", 980.5]]
        assert insight["record"]["original_session"] == session_id
        assert (await client.get(insight_url + "/rows", params={"version": 1})).status_code == 409
        edited = await client.post(insight_url + "/edit", json={"version": 1, "title": "Archive"})
        assert edited.json()["record"]["version"] == 2
        assert (await client.get(insight_path)).json()["items"][0]["record"]["title"] == "Archive"
        assert (await client.delete(insight_url, params={"version": 2})).status_code == 204
        assert (await client.get(history_path)).json()["items"] == []
        original = await client.get(
            f"/api/v1/query-sessions/{session_id}", params={"workspace_id": "workspace-restart"}
        )
        assert original.json()["presentation"] == chart
        assert original.json()["result_summary"]["row_count"] == 2


@pytest.mark.anyio
async def test_application_composes_and_manages_all_postgres_metadata_stores() -> None:
    await _reset_database()
    repository = PostgresReviewedQueryRepository(
        connection_factory=_reviewed_query_connection_factory()
    )
    await repository.create(
        _reviewed_snapshot(),
        created_at=datetime(2026, 11, 28, 13, tzinfo=UTC),
    )
    app = create_app(
        Settings(
            environment="test",
            app_database_dsn=SecretStr(_dsn()),
        )
    )

    assert isinstance(app.state.audit_store, PostgresAuditStore)
    assert isinstance(app.state.command_claim_store, PostgresCommandClaimStore)
    assert isinstance(app.state.execution_claim_store, PostgresExecutionClaimStore)
    assert isinstance(app.state.progress_event_store, PostgresProgressEventStore)
    assert isinstance(app.state.query_repository, PostgresReviewedQueryRepository)
    assert isinstance(app.state.feedback_repository, PostgresFeedbackRepository)
    assert isinstance(app.state.csv_source_repository, PostgresCsvSourceRepository)
    assert app.state.application_pool.closed

    async with app.router.lifespan_context(app):
        assert not app.state.application_pool.closed
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/query-sessions/session-pg",
                params={"workspace_id": "workspace-pg"},
            )
            expired_result = await client.get(
                "/api/v1/query-sessions/session-pg/results",
                params={"workspace_id": "workspace-pg"},
            )
            route = "/api/v1/workspaces/workspace-pg/history"
            listed = await client.get(route, params={"state": "succeeded", "kind": "AI Analysis"})
            assert listed.status_code == 200
            assert listed.json()["items"][0]["session_id"] == "session-pg"
            assert listed.json()["succeeded"] == 1
            assert (await client.get(route, params={"since": "2099-01-01"})).json()["matched"] == 0
            assert (await client.get(route, params={"cursor": "invalid"})).status_code == 422
            foreign = "/api/v1/workspaces/other/history"
            assert (await client.get(foreign)).json()["total"] == 0
            assert (await client.delete(foreign + "/session-pg")).status_code == 404
            assert (await client.delete(route + "/session-pg")).status_code == 204
            assert (await client.get(route)).json()["total"] == 0
        assert response.status_code == 200
        assert response.json()["session"]["state"] == "succeeded"
        assert response.json()["result"] is None
        assert response.json()["result_summary"] == {
            "columns": ["region", "net_revenue"],
            "row_count": 1,
            "is_truncated": False,
            "display_summary": "Returned 1 row across 2 columns",
            "export_reference": None,
        }
        assert expired_result.status_code == 409
        assert expired_result.json()["detail"] == "Complete result rows are no longer available"

    assert app.state.application_pool.closed
