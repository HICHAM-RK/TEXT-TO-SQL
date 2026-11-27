"""Behavior tests for the Stage 2 reviewed-query application seam."""

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.adapters.sqlglot_validation import SQLGlotValidatorFactory
from text_to_sql_api.application.contracts import QueryLimits, QueryResult
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.reviewed_queries import (
    REVIEWED_JOIN_QUESTION,
    REVIEWED_POLICY_VERSION,
    ReviewedQueryService,
)
from text_to_sql_api.domain import (
    ApprovalError,
    ApprovalStatus,
    ExecutionAuthorization,
    InvalidTransitionError,
    QuerySessionState,
    ValidationDisposition,
    ValidationPolicy,
)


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
            await query_service.execute(session_id="session-1", workspace_id="workspace-1")

        with pytest.raises(LookupError):
            query_service.approve(
                session_id="session-1",
                workspace_id="workspace-2",
            )

        approved = query_service.approve(
            session_id="session-1",
            workspace_id="workspace-1",
        )
        assert approved.session.approval is not None

        completed = await query_service.execute(
            session_id="session-1",
            workspace_id="workspace-1",
        )

        assert completed.session.state is QuerySessionState.SUCCEEDED
        assert completed.result is not None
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

        with pytest.raises(InvalidTransitionError):
            await query_service.execute(session_id="session-1", workspace_id="workspace-1")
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
        approved = query_service.approve(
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
            query_service.approve(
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
            query_service.approve(session_id="session-1", workspace_id="workspace-1")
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
        query_service.approve(
            session_id="session-join",
            workspace_id="workspace-1",
        )
        completed = await query_service.execute(
            session_id="session-join",
            workspace_id="workspace-1",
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
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=_validator_factory(),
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
        query_service.approve(
            session_id="session-failed",
            workspace_id="workspace-1",
        )

        with pytest.raises(RuntimeError, match="synthetic execution failure"):
            await query_service.execute(
                session_id="session-failed",
                workspace_id="workspace-1",
            )

        failed = query_service.get(
            session_id="session-failed",
            workspace_id="workspace-1",
        )
        assert failed.session.state is QuerySessionState.FAILED
        assert failed.session.approval is not None
        assert failed.session.approval.status is ApprovalStatus.CONSUMED
        assert failed.result is None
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
