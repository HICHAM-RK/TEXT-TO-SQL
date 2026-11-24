"""Behavior tests for the Query Session lifecycle seam."""

from datetime import UTC, datetime

import pytest

from text_to_sql_api.domain import (
    Approval,
    ExecutionContext,
    InvalidTransitionError,
    QuerySession,
    QuerySessionState,
    SourceStatus,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
    authorize_execution,
)


def test_query_session_follows_the_approved_workflow() -> None:
    session = QuerySession.create(session_id="session-1", workspace_id="workspace-1")

    for next_state in (
        QuerySessionState.UNDERSTANDING,
        QuerySessionState.RETRIEVING,
        QuerySessionState.PLANNING,
    ):
        session = session.transition_to(next_state)

    candidate = _candidate("candidate-1", "SELECT region FROM sales")
    session = session.prepare_candidate(candidate)
    report = ValidationReport.passed_for(candidate, checks=("read_only",))
    session = session.record_validation(report)
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )
    session = session.record_approval(approval)
    authorization = authorize_execution(
        context=_execution_context(),
        candidate=candidate,
        validation=report,
        approval=approval,
        attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
    )
    session = session.begin_execution(authorization)
    session = session.transition_to(QuerySessionState.SUCCEEDED)

    assert session.state is QuerySessionState.SUCCEEDED
    assert session.candidate_revision == 1


def test_generic_transition_cannot_bypass_execution_authorization() -> None:
    session = QuerySession.create(session_id="session-1", workspace_id="workspace-1")
    for next_state in (
        QuerySessionState.UNDERSTANDING,
        QuerySessionState.RETRIEVING,
        QuerySessionState.PLANNING,
    ):
        session = session.transition_to(next_state)
    candidate = _candidate("candidate-1", "SELECT region FROM sales")
    session = session.prepare_candidate(candidate)
    report = ValidationReport.passed_for(candidate, checks=("read_only",))
    session = session.record_validation(report)

    with pytest.raises(InvalidTransitionError):
        session.transition_to(QuerySessionState.EXECUTING)


def test_candidate_cannot_be_prepared_before_planning() -> None:
    session = QuerySession.create(session_id="session-1", workspace_id="workspace-1")

    with pytest.raises(InvalidTransitionError, match="cannot accept"):
        session.prepare_candidate(_candidate("candidate-1", "SELECT region FROM sales"))


def test_editing_sql_starts_a_revision_and_invalidates_validation_and_approval() -> None:
    session = QuerySession.create(session_id="session-1", workspace_id="workspace-1")
    for next_state in (
        QuerySessionState.UNDERSTANDING,
        QuerySessionState.RETRIEVING,
        QuerySessionState.PLANNING,
    ):
        session = session.transition_to(next_state)

    first_candidate = _candidate("candidate-1", "SELECT region FROM sales")
    session = session.prepare_candidate(first_candidate)
    report = ValidationReport.passed_for(first_candidate, checks=("read_only",))
    session = session.record_validation(report)
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=first_candidate,
        validation=report,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )
    session = session.record_approval(approval)

    edited_candidate = _candidate(
        "candidate-2", "SELECT DISTINCT region FROM sales ORDER BY region"
    )
    revised_session = session.prepare_candidate(edited_candidate)

    assert revised_session.state is QuerySessionState.VALIDATING
    assert revised_session.candidate_revision == 2
    assert revised_session.validation is None
    assert revised_session.approval is None
    assert revised_session.candidate_binding == edited_candidate.binding


def _candidate(candidate_id: str, sql: str) -> SQLCandidate:
    return SQLCandidate.create(
        candidate_id=candidate_id,
        sql=sql,
        dialect="duckdb",
        source_id="source-1",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        evidence_bundle_id="evidence-1",
        query_plan_id="plan-1",
        author=SQLCandidateAuthor.USER,
    )


def _execution_context() -> ExecutionContext:
    return ExecutionContext(
        source_id="source-1",
        source_status=SourceStatus.ACTIVE,
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
    )
