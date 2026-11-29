"""Feedback submission and pending human-review use cases."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from text_to_sql_api.application.ports import AuditStore
from text_to_sql_api.application.reviewed_queries import ReviewedQuerySnapshot
from text_to_sql_api.domain import (
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    CandidateBinding,
    DomainError,
    Feedback,
    FeedbackRating,
    QuerySessionState,
    ReviewCandidate,
)


@dataclass(frozen=True, slots=True)
class FeedbackSubmission:
    """One feedback record and its optional pending review candidate."""

    workspace_id: str
    feedback: Feedback
    review_candidate: ReviewCandidate | None
    created_at: datetime
    created: bool


class FeedbackRepository(Protocol):
    """Persist idempotent feedback and a non-retrievable pending review queue."""

    async def submit(
        self,
        submission: FeedbackSubmission,
        *,
        key_hash: str,
        request_fingerprint: str,
    ) -> FeedbackSubmission: ...

    async def list_pending(self, *, workspace_id: str) -> tuple[ReviewCandidate, ...]: ...


class QuerySessionReader(Protocol):
    """Read authoritative Query Session state required to accept feedback."""

    async def get(
        self,
        *,
        session_id: str,
        workspace_id: str,
    ) -> ReviewedQuerySnapshot: ...


class FeedbackService:
    """Validate feedback against authoritative Query Session state."""

    def __init__(
        self,
        *,
        query_sessions: QuerySessionReader,
        repository: FeedbackRepository,
        audit_store: AuditStore,
        feedback_id_factory: Callable[[], str],
        review_id_factory: Callable[[], str],
        audit_event_id_factory: Callable[[], str],
        clock: Callable[[], datetime],
    ) -> None:
        self._query_sessions = query_sessions
        self._repository = repository
        self._audit_store = audit_store
        self._feedback_id_factory = feedback_id_factory
        self._review_id_factory = review_id_factory
        self._audit_event_id_factory = audit_event_id_factory
        self._clock = clock

    async def submit(
        self,
        *,
        workspace_id: str,
        session_id: str,
        rating: FeedbackRating,
        corrected_meaning: str | None,
        corrected_sql: str | None,
        idempotency_key: str,
    ) -> FeedbackSubmission:
        """Record one user judgment without granting its correction retrieval influence."""

        if not idempotency_key or len(idempotency_key) > 200:
            raise ValueError("Idempotency key must contain between 1 and 200 characters")
        snapshot = await self._query_sessions.get(
            session_id=session_id,
            workspace_id=workspace_id,
        )
        if snapshot.session.state not in {
            QuerySessionState.SUCCEEDED,
            QuerySessionState.FAILED,
            QuerySessionState.BLOCKED,
            QuerySessionState.ABSTAINED,
        }:
            raise DomainError(
                "Feedback requires a completed, blocked, failed, or abstained session"
            )
        meaning = _optional_text(corrected_meaning)
        sql = _optional_text(corrected_sql)
        if rating is FeedbackRating.CORRECT and (meaning is not None or sql is not None):
            raise DomainError("Correct feedback cannot include a proposed correction")
        if rating is FeedbackRating.NEEDS_CORRECTION and meaning is None and sql is None:
            raise DomainError("Needs-correction feedback requires corrected meaning or SQL")

        feedback_id = self._feedback_id_factory()
        if not feedback_id:
            raise ValueError("Generated Feedback identifier is invalid")
        feedback = Feedback(
            feedback_id=feedback_id,
            session_id=session_id,
            rating=rating,
            corrected_meaning=meaning,
            corrected_sql=sql,
        )
        review_candidate = None
        if meaning is not None or sql is not None:
            review_id = self._review_id_factory()
            if not review_id:
                raise ValueError("Generated Review Candidate identifier is invalid")
            review_candidate = ReviewCandidate.from_feedback(
                review_id=review_id,
                feedback=feedback,
            )
        request_fingerprint = _feedback_fingerprint(
            workspace_id=workspace_id,
            session_id=session_id,
            rating=rating,
            corrected_meaning=meaning,
            corrected_sql=sql,
        )
        stored = await self._repository.submit(
            FeedbackSubmission(
                workspace_id=workspace_id,
                feedback=feedback,
                review_candidate=review_candidate,
                created_at=self._clock(),
                created=True,
            ),
            key_hash=hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest(),
            request_fingerprint=request_fingerprint,
        )
        if not stored.created:
            return stored

        binding = snapshot.candidate.binding if snapshot.candidate is not None else None
        await self._append_audit(
            workspace_id=workspace_id,
            session_id=session_id,
            kind=AuditEventKind.FEEDBACK_SUBMITTED,
            status=rating.value,
            binding=binding,
        )
        if review_candidate is not None:
            await self._append_audit(
                workspace_id=workspace_id,
                session_id=session_id,
                kind=AuditEventKind.REVIEW_CANDIDATE_QUEUED,
                status=review_candidate.status.value,
                binding=binding,
            )
        return stored

    async def list_pending(self, *, workspace_id: str) -> tuple[ReviewCandidate, ...]:
        """List only pending corrections owned by one workspace."""

        return await self._repository.list_pending(workspace_id=workspace_id)

    async def _append_audit(
        self,
        *,
        workspace_id: str,
        session_id: str,
        kind: AuditEventKind,
        status: str,
        binding: CandidateBinding | None,
    ) -> None:
        event_id = self._audit_event_id_factory()
        if not event_id:
            raise ValueError("Generated Audit Event identifier is invalid")
        await self._audit_store.append(
            AuditEvent(
                event_id=event_id,
                session_id=session_id,
                workspace_id=workspace_id,
                actor_type=AuditActorType.USER,
                kind=kind,
                occurred_at=self._clock(),
                source_id=binding.source_id if binding is not None else None,
                candidate_fingerprint=(
                    binding.candidate_fingerprint if binding is not None else None
                ),
                catalog_version=(binding.catalog_version if binding is not None else None),
                semantic_version=(binding.semantic_version if binding is not None else None),
                policy_version=(binding.policy_version if binding is not None else None),
                execution_id=None,
                status=status,
            )
        )


def _optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


def _feedback_fingerprint(
    *,
    workspace_id: str,
    session_id: str,
    rating: FeedbackRating,
    corrected_meaning: str | None,
    corrected_sql: str | None,
) -> str:
    material = "\x00".join(
        (
            "feedback-v1",
            workspace_id,
            session_id,
            rating.value,
            corrected_meaning or "",
            corrected_sql or "",
        )
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


__all__ = [
    "FeedbackRepository",
    "FeedbackService",
    "FeedbackSubmission",
    "QuerySessionReader",
]
