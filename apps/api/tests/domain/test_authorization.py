"""Behavior tests for validation, approval, and execution binding."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from text_to_sql_api.domain import (
    Approval,
    ApprovalError,
    ApprovalStatus,
    BindingMismatchError,
    ExecutionContext,
    InactiveSourceError,
    SourceStatus,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
    authorize_execution,
)

BASE_CONTEXT = ExecutionContext(
    source_id="source-1",
    source_status=SourceStatus.ACTIVE,
    catalog_version="catalog-v1",
    semantic_version="semantic-v1",
    policy_version="policy-v1",
)


def test_edited_sql_cannot_reuse_validation_or_approval() -> None:
    candidate = _candidate("SELECT region, SUM(net_revenue) FROM sales GROUP BY region")
    report = ValidationReport.passed_for(candidate, checks=("single_read_statement",))
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )
    edited_candidate = _candidate(
        "SELECT region, SUM(net_revenue) FROM sales GROUP BY region ORDER BY region"
    )

    with pytest.raises(BindingMismatchError, match="SQL Candidate"):
        authorize_execution(
            context=_context(),
            candidate=edited_candidate,
            validation=report,
            approval=approval,
            attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
        )


def test_execution_attempt_consumes_one_approval() -> None:
    candidate = _candidate("SELECT region FROM sales")
    report = ValidationReport.passed_for(candidate, checks=("single_read_statement",))
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )

    authorization = authorize_execution(
        context=_context(),
        candidate=candidate,
        validation=report,
        approval=approval,
        attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
    )

    assert approval.status is ApprovalStatus.GRANTED
    assert authorization.approval.status is ApprovalStatus.CONSUMED
    assert authorization.approval.consumed_at == datetime(2026, 11, 24, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "drifted_context",
    (
        replace(BASE_CONTEXT, source_id="source-2"),
        replace(BASE_CONTEXT, catalog_version="catalog-v2"),
        replace(BASE_CONTEXT, semantic_version="semantic-v2"),
        replace(BASE_CONTEXT, policy_version="policy-v2"),
    ),
)
def test_current_execution_context_must_match_every_candidate_version(
    drifted_context: ExecutionContext,
) -> None:
    candidate = _candidate("SELECT region FROM sales")
    report = ValidationReport.passed_for(candidate, checks=("single_read_statement",))
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )

    with pytest.raises(BindingMismatchError, match="context"):
        authorize_execution(
            context=drifted_context,
            candidate=candidate,
            validation=report,
            approval=approval,
            attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
        )


def test_non_active_source_cannot_execute() -> None:
    candidate = _candidate("SELECT region FROM sales")
    report = ValidationReport.passed_for(candidate, checks=("single_read_statement",))
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )

    with pytest.raises(InactiveSourceError, match="active Data Source"):
        authorize_execution(
            context=replace(_context(), source_status=SourceStatus.DISABLED),
            candidate=candidate,
            validation=report,
            approval=approval,
            attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
        )


def test_model_recommendation_cannot_override_rejected_validation() -> None:
    candidate = _candidate("SELECT * FROM customers")
    report = ValidationReport.rejected_for(
        candidate,
        checks=("model_recommended", "sensitive_field_denied"),
    )

    with pytest.raises(ApprovalError, match="passed Validation Report"):
        Approval.grant(
            approval_id="approval-1",
            candidate=candidate,
            validation=report,
            granted_at=datetime(2026, 11, 24, tzinfo=UTC),
        )


def _candidate(sql: str) -> SQLCandidate:
    return SQLCandidate.create(
        candidate_id="candidate-1",
        sql=sql,
        dialect="duckdb",
        source_id="source-1",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        evidence_bundle_id="evidence-1",
        query_plan_id="plan-1",
        author=SQLCandidateAuthor.AGENT,
    )


def _context() -> ExecutionContext:
    return BASE_CONTEXT
