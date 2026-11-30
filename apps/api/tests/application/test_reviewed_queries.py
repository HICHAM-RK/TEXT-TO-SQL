"""Behavior tests for the reviewed-query application seam."""

import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
from text_to_sql_api.adapters.in_memory_command_claims import InMemoryCommandClaimStore
from text_to_sql_api.adapters.in_memory_execution_claims import InMemoryExecutionClaimStore
from text_to_sql_api.adapters.in_memory_progress import InMemoryProgressEventStore
from text_to_sql_api.adapters.in_memory_results import InMemoryResultStore
from text_to_sql_api.adapters.in_memory_reviewed_queries import (
    InMemoryReviewedQueryRepository,
)
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.adapters.sqlglot_validation import SQLGlotValidatorFactory
from text_to_sql_api.application.contracts import (
    CommandClaim,
    CommandClaimStatus,
    ProgressStage,
    ProgressStatus,
    QueryLimits,
    QueryResult,
)
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.errors import (
    IdempotencyConflictError,
    IdempotencyInProgressError,
)
from text_to_sql_api.application.reviewed_queries import (
    REVIEWED_JOIN_QUESTION,
    REVIEWED_POLICY_VERSION,
    ReviewedQueryService,
    ReviewedQuerySnapshot,
    _command_request_fingerprint,
)
from text_to_sql_api.domain import (
    ApprovalError,
    ApprovalStatus,
    AuditEventKind,
    DomainError,
    ExecutionAttemptFailedError,
    ExecutionAuthorization,
    InvalidTransitionError,
    QuerySession,
    QuerySessionState,
    ValidationDisposition,
    ValidationPolicy,
)


@pytest.mark.anyio
async def test_startup_reconciles_applied_and_unknown_command_claims(tmp_path: Path) -> None:
    now = datetime(2026, 11, 29, 18, tzinfo=UTC)
    repository = InMemoryReviewedQueryRepository()
    command_store = InMemoryCommandClaimStore()
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(root=tmp_path / "uploads", max_file_bytes=1024),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "unused-source",
        catalog_version_factory=lambda: "unused-catalog",
    )
    snapshot = ReviewedQuerySnapshot(
        source_id="source-recovered",
        question="What is net revenue by region?",
        session=QuerySession(
            session_id="session-recovered",
            workspace_id="workspace-1",
            state=QuerySessionState.UNDERSTANDING,
            candidate_revision=0,
        ),
        evidence=None,
        plan=None,
        candidate=None,
        validation=None,
        result=None,
    )
    await repository.create(snapshot, created_at=now)
    applied = CommandClaim(
        workspace_id="workspace-1",
        key_hash="a" * 64,
        request_fingerprint=_command_request_fingerprint(
            command_kind="start",
            workspace_id="workspace-1",
            session_id=None,
            payload=(snapshot.source_id, snapshot.question),
        ),
        command_kind="start",
        session_id="session-recovered",
        status=CommandClaimStatus.IN_FLIGHT,
        created_at=now,
        updated_at=now,
    )
    missing = CommandClaim(
        workspace_id="workspace-1",
        key_hash="b" * 64,
        request_fingerprint="c" * 64,
        command_kind="start",
        session_id="session-missing",
        status=CommandClaimStatus.IN_FLIGHT,
        created_at=now,
        updated_at=now,
    )
    await command_store.claim(applied)
    await command_store.claim(missing)
    service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=repository,
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "unused-session",
        clock=lambda: now,
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
        command_claim_store=command_store,
    )

    try:
        await service.reconcile_unresolved_commands()
        await service.reconcile_unresolved_commands()
        assert (await command_store.claim(applied)).claim.status is CommandClaimStatus.COMPLETED
        assert (await command_store.claim(missing)).claim.status is CommandClaimStatus.UNKNOWN
    finally:
        await source_service.close()


@pytest.mark.anyio
async def test_reviewed_query_requires_approval_and_executes_only_once(tmp_path: Path) -> None:
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "session-1",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(
                b"region,net_revenue\nNorth,1250.00\nSouth,980.50\nNorth,1430.25\nWest,760.00\n"
            ),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v1",
        )
        prepared = await query_service.start(
            workspace_id="workspace-1",
            source_id="source-1",
            question="What is net revenue by region?",
        )

        assert prepared.session.state is QuerySessionState.AWAITING_APPROVAL
        assert prepared.validation is not None
        assert prepared.candidate is not None
        assert prepared.result is None

        with pytest.raises(InvalidTransitionError):
            await query_service.execute(
                session_id="session-1",
                workspace_id="workspace-1",
                idempotency_key="before-approval",
            )

        with pytest.raises(LookupError):
            await query_service.approve(
                session_id="session-1",
                workspace_id="workspace-2",
            )

        approved = await query_service.approve(
            session_id="session-1",
            workspace_id="workspace-1",
        )
        assert approved.session.approval is not None

        completed = await query_service.execute(
            session_id="session-1",
            workspace_id="workspace-1",
            idempotency_key="first-execution",
        )

        assert completed.session.state is QuerySessionState.SUCCEEDED
        assert completed.result is not None
        assert completed.candidate is not None
        assert completed.result.columns == ("region", "net_revenue")
        assert tuple(row[0] for row in completed.result.rows) == (
            "North",
            "South",
            "West",
        )
        assert tuple(row[1] for row in completed.result.rows) == pytest.approx(
            (2680.25, 980.5, 760.0)
        )
        assert completed.result.is_truncated is False
        assert completed.result_summary is not None
        assert completed.result_summary.row_count == 3
        page = await query_service.result_page(
            session_id="session-1",
            workspace_id="workspace-1",
            offset=1,
            limit=1,
        )
        assert page.rows[0][0] == "South"
        assert page.rows[0][1] == pytest.approx(980.5)

        with pytest.raises(InvalidTransitionError):
            await query_service.execute(
                session_id="session-1",
                workspace_id="workspace-1",
                idempotency_key="second-execution",
            )

        await query_service.revise_sql(
            session_id="session-1",
            workspace_id="workspace-1",
            sql=completed.candidate.sql,
        )
        with pytest.raises(InvalidTransitionError, match="no completed result"):
            await query_service.result_page(
                session_id="session-1",
                workspace_id="workspace-1",
                offset=0,
                limit=10,
            )
    finally:
        await source_service.close()


@pytest.mark.anyio
async def test_sql_edit_invalidates_approval_and_revalidates_the_new_revision(
    tmp_path: Path,
) -> None:
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "session-edit",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,1250.00\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v1",
        )
        prepared = await query_service.start(
            workspace_id="workspace-1",
            source_id="source-1",
            question="What is net revenue by region?",
        )
        approved = await query_service.approve(
            session_id="session-edit",
            workspace_id="workspace-1",
        )
        assert prepared.candidate is not None
        original_fingerprint = prepared.candidate.binding.candidate_fingerprint
        assert approved.session.approval is not None

        blocked = await query_service.revise_sql(
            session_id="session-edit",
            workspace_id="workspace-1",
            sql="DELETE FROM uploaded_data",
        )

        assert blocked.session.state is QuerySessionState.BLOCKED
        assert blocked.session.candidate_revision == 2
        assert blocked.session.approval is None
        assert blocked.validation is not None
        assert blocked.validation.disposition is ValidationDisposition.REJECTED
        assert blocked.candidate is not None
        assert blocked.candidate.binding.candidate_fingerprint != original_fingerprint
        assert blocked.result is None
        with pytest.raises(ApprovalError):
            await query_service.approve(
                session_id="session-edit",
                workspace_id="workspace-1",
            )
    finally:
        await source_service.close()


@pytest.mark.anyio
async def test_unsupported_question_abstains_without_a_candidate(tmp_path: Path) -> None:
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "session-1",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,1250.00\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v1",
        )

        abstained = await query_service.start(
            workspace_id="workspace-1",
            source_id="source-1",
            question="Delete every row",
        )

        assert abstained.session.state is QuerySessionState.ABSTAINED
        assert abstained.evidence is None
        assert abstained.plan is None
        assert abstained.candidate is None
        assert abstained.validation is None
        with pytest.raises(InvalidTransitionError):
            await query_service.approve(session_id="session-1", workspace_id="workspace-1")
    finally:
        await source_service.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("approve_relationship", "expected_state"),
    [
        (False, QuerySessionState.ABSTAINED),
        (True, QuerySessionState.AWAITING_APPROVAL),
    ],
)
async def test_reviewed_join_requires_an_approved_catalog_relationship(
    tmp_path: Path,
    approve_relationship: bool,
    expected_state: QuerySessionState,
) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "session-join",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="orders.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"customer_id,net_revenue\n1,100\n1,50\n2,75\n3,25\n"),
        )
        reviewing = await source_service.add_csv_file(
            workspace_id="workspace-1",
            source_id="source-1",
            submitted_filename="customers.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"customer_id,segment\n1,Enterprise\n2,SMB\n3,SMB\n"),
        )
        proposal_id = reviewing.relationship_proposals[0].proposal_id
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v2",
            approved_relationship_ids=(proposal_id,) if approve_relationship else (),
        )

        prepared = await query_service.start(
            workspace_id="workspace-1",
            source_id="source-1",
            question=REVIEWED_JOIN_QUESTION,
        )

        assert prepared.session.state is expected_state
        if not approve_relationship:
            assert prepared.candidate is None
            assert prepared.validation is None
            return

        assert prepared.plan is not None
        assert prepared.plan.relationship_ids == (proposal_id,)
        assert prepared.candidate is not None
        assert "JOIN customers" in prepared.candidate.sql
        await query_service.approve(
            session_id="session-join",
            workspace_id="workspace-1",
        )
        completed = await query_service.execute(
            session_id="session-join",
            workspace_id="workspace-1",
            idempotency_key="join-execution",
        )

        assert completed.result is not None
        assert completed.result.columns == ("segment", "net_revenue")
        assert completed.result.rows == (("Enterprise", 150.0), ("SMB", 100.0))
    finally:
        await source_service.close()


@pytest.mark.anyio
async def test_failed_execution_remains_available_as_authoritative_session_state(
    tmp_path: Path,
) -> None:
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=FailingExecuteCsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    audit_store = InMemoryAuditStore()
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=audit_store,
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: "execution-failed",
        session_id_factory=lambda: "session-failed",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,100\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v1",
        )
        await query_service.start(
            workspace_id="workspace-1",
            source_id="source-1",
            question="What is net revenue by region?",
        )
        await query_service.approve(
            session_id="session-failed",
            workspace_id="workspace-1",
        )

        with pytest.raises(
            ExecutionAttemptFailedError,
            match="Execution failed without exposing private source details",
        ):
            await query_service.execute(
                session_id="session-failed",
                workspace_id="workspace-1",
                idempotency_key="failed-execution",
            )
        with pytest.raises(
            DomainError,
            match="Execution failed without exposing private source details",
        ):
            await query_service.execute(
                session_id="session-failed",
                workspace_id="workspace-1",
                idempotency_key="failed-execution",
            )

        failed = await query_service.get(
            session_id="session-failed",
            workspace_id="workspace-1",
        )
        assert failed.session.state is QuerySessionState.FAILED
        assert failed.session.approval is not None
        assert failed.session.approval.status is ApprovalStatus.CONSUMED
        assert failed.result is None
        trail = await audit_store.read(
            workspace_id="workspace-1",
            session_id="session-failed",
        )
        assert tuple(event.kind for event in trail.events[-2:]) == (
            AuditEventKind.EXECUTION_ATTEMPTED,
            AuditEventKind.EXECUTION_FAILED,
        )
        assert all(event.execution_id == "execution-failed" for event in trail.events[-2:])
    finally:
        await source_service.close()


class FailingExecuteCsvDuckDBAdapter(CsvDuckDBAdapter):
    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        raise RuntimeError("synthetic execution failure")


def _validator_factory() -> SQLGlotValidatorFactory:
    return SQLGlotValidatorFactory(policy=ValidationPolicy(version=REVIEWED_POLICY_VERSION))


@pytest.mark.anyio
async def test_execution_paths_write_one_complete_privacy_shaped_audit_trail(
    tmp_path: Path,
) -> None:
    audit_store = InMemoryAuditStore()
    progress_store = InMemoryProgressEventStore()
    event_ids = iter(f"event-{index}" for index in range(1, 8))
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-audit",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-audit",
        catalog_version_factory=lambda: "catalog-audit-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=audit_store,
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=progress_store,
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: next(event_ids),
        execution_id_factory=lambda: "execution-1",
        session_id_factory=lambda: "session-audit",
        clock=lambda: datetime(2026, 11, 27, 15, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,1250.00\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-audit",
            catalog_version="catalog-audit-v1",
        )
        prepared = await query_service.start(
            workspace_id="workspace-1",
            source_id="source-audit",
            question="What is net revenue by region?",
        )

        with pytest.raises(InvalidTransitionError):
            await query_service.execute(
                session_id="session-audit",
                workspace_id="workspace-1",
                idempotency_key="audit-before-approval",
            )
        await query_service.approve(
            session_id="session-audit",
            workspace_id="workspace-1",
        )
        await query_service.execute(
            session_id="session-audit",
            workspace_id="workspace-1",
            idempotency_key="audit-execution",
        )

        trail = await audit_store.read(
            workspace_id="workspace-1",
            session_id="session-audit",
        )
        assert tuple(event.kind for event in trail.events) == (
            AuditEventKind.CANDIDATE_CREATED,
            AuditEventKind.VALIDATION_COMPLETED,
            AuditEventKind.EXECUTION_BLOCKED,
            AuditEventKind.APPROVAL_GRANTED,
            AuditEventKind.EXECUTION_ATTEMPTED,
            AuditEventKind.EXECUTION_SUCCEEDED,
        )
        assert len({event.event_id for event in trail.events}) == len(trail.events)
        assert prepared.candidate is not None
        assert all(
            event.candidate_fingerprint == prepared.candidate.binding.candidate_fingerprint
            for event in trail.events
        )
        assert trail.events[-2].execution_id == "execution-1"
        assert trail.events[-1].execution_id == "execution-1"
        progress = await progress_store.read_after(
            workspace_id="workspace-1",
            session_id="session-audit",
            after_event_id=None,
            limit=100,
        )
        assert tuple((event.stage, event.status) for event in progress) == (
            (ProgressStage.UNDERSTAND, ProgressStatus.STARTED),
            (ProgressStage.UNDERSTAND, ProgressStatus.COMPLETED),
            (ProgressStage.RETRIEVE, ProgressStatus.COMPLETED),
            (ProgressStage.PLAN, ProgressStatus.COMPLETED),
            (ProgressStage.VALIDATE, ProgressStatus.STARTED),
            (ProgressStage.VALIDATE, ProgressStatus.COMPLETED),
            (ProgressStage.EXPLAIN, ProgressStatus.COMPLETED),
            (ProgressStage.AWAIT_APPROVAL, ProgressStatus.AWAITING_APPROVAL),
            (ProgressStage.EXECUTE, ProgressStatus.BLOCKED),
            (ProgressStage.AWAIT_APPROVAL, ProgressStatus.COMPLETED),
            (ProgressStage.EXECUTE, ProgressStatus.STARTED),
            (ProgressStage.EXECUTE, ProgressStatus.COMPLETED),
        )
        assert all("1250" not in event.display_message for event in progress)
    finally:
        await source_service.close()


@pytest.mark.anyio
async def test_execution_key_is_atomic_replayable_and_bound_to_its_request(
    tmp_path: Path,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    adapters: list[BlockingExecuteCsvDuckDBAdapter] = []
    session_ids = iter(("session-first", "session-second"))

    def adapter_factory(
        *,
        source_id: str,
        catalog_version: str,
        tables: Mapping[str, Path],
        sensitive_fields: frozenset[str],
    ) -> CsvDuckDBAdapter:
        adapter = BlockingExecuteCsvDuckDBAdapter(
            started=started,
            release=release,
            source_id=source_id,
            catalog_version=catalog_version,
            tables=tables,
            sensitive_fields=sensitive_fields,
        )
        adapters.append(adapter)
        return adapter

    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-idempotency",
        ),
        adapter_factory=adapter_factory,
        source_id_factory=lambda: "source-idempotency",
        catalog_version_factory=lambda: "catalog-idempotency-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: next(session_ids),
        clock=lambda: datetime(2026, 11, 27, 16, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,1250.00\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-idempotency",
            catalog_version="catalog-idempotency-v1",
        )
        for expected_session_id in ("session-first", "session-second"):
            prepared = await query_service.start(
                workspace_id="workspace-1",
                source_id="source-idempotency",
                question="What is net revenue by region?",
            )
            assert prepared.session.session_id == expected_session_id
            await query_service.approve(
                session_id=expected_session_id,
                workspace_id="workspace-1",
            )

        first_attempt = asyncio.create_task(
            query_service.execute(
                session_id="session-first",
                workspace_id="workspace-1",
                idempotency_key="run-first",
            )
        )
        await asyncio.wait_for(started.wait(), timeout=1)

        with pytest.raises(IdempotencyInProgressError):
            await query_service.execute(
                session_id="session-first",
                workspace_id="workspace-1",
                idempotency_key="run-first",
            )

        release.set()
        completed = await first_attempt
        replayed = await query_service.execute(
            session_id="session-first",
            workspace_id="workspace-1",
            idempotency_key="run-first",
        )

        assert replayed is completed
        assert adapters[0].execute_calls == 1

        with pytest.raises(IdempotencyConflictError):
            await query_service.execute(
                session_id="session-second",
                workspace_id="workspace-1",
                idempotency_key="run-first",
            )
        assert adapters[0].execute_calls == 1
        second = await query_service.get(
            session_id="session-second",
            workspace_id="workspace-1",
        )
        assert second.session.state is QuerySessionState.AWAITING_APPROVAL
    finally:
        release.set()
        await source_service.close()


@pytest.mark.anyio
async def test_interrupted_execution_is_reconciled_as_audited_unknown_outcome(
    tmp_path: Path,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    claim_store = InMemoryExecutionClaimStore()
    audit_store = InMemoryAuditStore()
    progress_store = InMemoryProgressEventStore()

    def adapter_factory(
        *,
        source_id: str,
        catalog_version: str,
        tables: Mapping[str, Path],
        sensitive_fields: frozenset[str],
    ) -> CsvDuckDBAdapter:
        return BlockingExecuteCsvDuckDBAdapter(
            started=started,
            release=release,
            source_id=source_id,
            catalog_version=catalog_version,
            tables=tables,
            sensitive_fields=sensitive_fields,
        )

    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-recovery",
        ),
        adapter_factory=adapter_factory,
        source_id_factory=lambda: "source-recovery",
        catalog_version_factory=lambda: "catalog-recovery-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
        audit_store=audit_store,
        execution_claim_store=claim_store,
        progress_event_store=progress_store,
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: "execution-recovery",
        session_id_factory=lambda: "session-recovery",
        clock=lambda: datetime(2026, 11, 29, 16, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )

    try:
        await source_service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"region,net_revenue\nNorth,1250.00\n"),
        )
        await source_service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-recovery",
            catalog_version="catalog-recovery-v1",
        )
        await query_service.start(
            workspace_id="workspace-1",
            source_id="source-recovery",
            question="What is net revenue by region?",
        )
        await query_service.approve(
            session_id="session-recovery",
            workspace_id="workspace-1",
        )

        interrupted = asyncio.create_task(
            query_service.execute(
                session_id="session-recovery",
                workspace_id="workspace-1",
                idempotency_key="interrupted-run",
            )
        )
        await asyncio.wait_for(started.wait(), timeout=1)
        interrupted.cancel()
        with pytest.raises(asyncio.CancelledError):
            await interrupted

        assert len(await claim_store.list_unresolved()) == 1
        await query_service.reconcile_unresolved_executions()
        await query_service.reconcile_unresolved_executions()

        assert await claim_store.list_unresolved() == ()
        with pytest.raises(IdempotencyInProgressError, match="outcome is unknown"):
            await query_service.execute(
                session_id="session-recovery",
                workspace_id="workspace-1",
                idempotency_key="interrupted-run",
            )
        trail = await audit_store.read(
            workspace_id="workspace-1",
            session_id="session-recovery",
        )
        execution_events = tuple(
            event for event in trail.events if event.execution_id == "execution-recovery"
        )
        assert tuple(event.kind for event in execution_events) == (
            AuditEventKind.EXECUTION_ATTEMPTED,
            AuditEventKind.EXECUTION_OUTCOME_UNKNOWN,
        )
        progress = await progress_store.read_after(
            workspace_id="workspace-1",
            session_id="session-recovery",
            after_event_id=None,
            limit=100,
        )
        unknown_events = tuple(
            event for event in progress if event.status is ProgressStatus.UNKNOWN
        )
        assert len(unknown_events) == 1
        assert "1250" not in unknown_events[0].display_message
    finally:
        release.set()
        await source_service.close()


class BlockingExecuteCsvDuckDBAdapter(CsvDuckDBAdapter):
    def __init__(
        self,
        *,
        started: asyncio.Event,
        release: asyncio.Event,
        source_id: str,
        catalog_version: str,
        tables: Mapping[str, Path],
        sensitive_fields: frozenset[str],
    ) -> None:
        super().__init__(
            source_id=source_id,
            catalog_version=catalog_version,
            tables=tables,
            sensitive_fields=sensitive_fields,
        )
        self._started = started
        self._release = release
        self.execute_calls = 0

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        self.execute_calls += 1
        self._started.set()
        await self._release.wait()
        return await super().execute(query, limits)
