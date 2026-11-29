"""Behavior tests for feedback and the pending human-review queue."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
from text_to_sql_api.adapters.in_memory_feedback import InMemoryFeedbackRepository
from text_to_sql_api.application.errors import FeedbackIdempotencyConflictError
from text_to_sql_api.application.feedback import FeedbackService
from text_to_sql_api.application.reviewed_queries import ReviewedQuerySnapshot
from text_to_sql_api.domain import (
    AuditEventKind,
    DomainError,
    FeedbackRating,
    QuerySession,
    QuerySessionState,
)


class _QuerySessionReader:
    def __init__(self, state: QuerySessionState) -> None:
        self._snapshot = ReviewedQuerySnapshot(
            source_id="source-1",
            question="What is net revenue by region?",
            session=QuerySession(
                session_id="session-1",
                workspace_id="workspace-1",
                state=state,
                candidate_revision=0,
            ),
            evidence=None,
            plan=None,
            candidate=None,
            validation=None,
            result=None,
        )

    async def get(
        self,
        *,
        session_id: str,
        workspace_id: str,
    ) -> ReviewedQuerySnapshot:
        if (
            session_id != self._snapshot.session.session_id
            or workspace_id != self._snapshot.session.workspace_id
        ):
            raise LookupError("Query Session was not found in this workspace")
        return self._snapshot


def _service(
    *,
    state: QuerySessionState,
) -> tuple[FeedbackService, InMemoryAuditStore]:
    feedback_ids = iter(("feedback-1", "feedback-replay", "feedback-conflict", "feedback-2"))
    review_ids = iter(("review-1", "review-replay", "review-conflict"))
    audit_ids = iter(("audit-1", "audit-2", "audit-3"))
    audit_store = InMemoryAuditStore()
    return (
        FeedbackService(
            query_sessions=_QuerySessionReader(state),
            repository=InMemoryFeedbackRepository(),
            audit_store=audit_store,
            feedback_id_factory=lambda: next(feedback_ids),
            review_id_factory=lambda: next(review_ids),
            audit_event_id_factory=lambda: next(audit_ids),
            clock=lambda: datetime(2026, 11, 29, 14, tzinfo=UTC),
        ),
        audit_store,
    )


@pytest.mark.anyio
async def test_correction_is_idempotent_audited_and_pending_only() -> None:
    service, audit_store = _service(state=QuerySessionState.ABSTAINED)

    submitted = await service.submit(
        workspace_id="workspace-1",
        session_id="session-1",
        rating=FeedbackRating.NEEDS_CORRECTION,
        corrected_meaning="Use recognized revenue",
        corrected_sql=None,
        idempotency_key="feedback-key",
    )
    replayed = await service.submit(
        workspace_id="workspace-1",
        session_id="session-1",
        rating=FeedbackRating.NEEDS_CORRECTION,
        corrected_meaning="Use recognized revenue",
        corrected_sql=None,
        idempotency_key="feedback-key",
    )

    assert submitted.created is True
    assert replayed.created is False
    assert replayed.feedback == submitted.feedback
    assert replayed.review_candidate == submitted.review_candidate
    pending = await service.list_pending(workspace_id="workspace-1")
    assert pending == (submitted.review_candidate,)
    assert pending[0] is not None
    assert pending[0].is_retrievable is False
    assert await service.list_pending(workspace_id="workspace-2") == ()
    trail = await audit_store.read(workspace_id="workspace-1", session_id="session-1")
    assert tuple(event.kind for event in trail.events) == (
        AuditEventKind.FEEDBACK_SUBMITTED,
        AuditEventKind.REVIEW_CANDIDATE_QUEUED,
    )

    with pytest.raises(FeedbackIdempotencyConflictError, match="different feedback"):
        await service.submit(
            workspace_id="workspace-1",
            session_id="session-1",
            rating=FeedbackRating.INCORRECT,
            corrected_meaning=None,
            corrected_sql=None,
            idempotency_key="feedback-key",
        )


@pytest.mark.anyio
async def test_feedback_rules_reject_nonterminal_or_invalid_corrections() -> None:
    active_service, _ = _service(state=QuerySessionState.AWAITING_APPROVAL)
    with pytest.raises(DomainError, match="completed"):
        await active_service.submit(
            workspace_id="workspace-1",
            session_id="session-1",
            rating=FeedbackRating.CORRECT,
            corrected_meaning=None,
            corrected_sql=None,
            idempotency_key="feedback-active",
        )

    terminal_service, _ = _service(state=QuerySessionState.ABSTAINED)
    with pytest.raises(DomainError, match="requires corrected"):
        await terminal_service.submit(
            workspace_id="workspace-1",
            session_id="session-1",
            rating=FeedbackRating.NEEDS_CORRECTION,
            corrected_meaning="   ",
            corrected_sql=None,
            idempotency_key="feedback-empty",
        )
    with pytest.raises(DomainError, match="cannot include"):
        await terminal_service.submit(
            workspace_id="workspace-1",
            session_id="session-1",
            rating=FeedbackRating.CORRECT,
            corrected_meaning="A correction",
            corrected_sql=None,
            idempotency_key="feedback-correct",
        )
