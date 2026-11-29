"""PostgreSQL feedback and pending human-review repository."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, cast

from text_to_sql_api.application.errors import FeedbackIdempotencyConflictError
from text_to_sql_api.application.feedback import FeedbackSubmission
from text_to_sql_api.domain import (
    CandidateBinding,
    Feedback,
    FeedbackRating,
    ReviewCandidate,
    ReviewStatus,
)


class AsyncFeedbackCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...

    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncFeedbackConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncFeedbackCursor: ...


type FeedbackConnectionFactory = Callable[[], AbstractAsyncContextManager[AsyncFeedbackConnection]]

_LOCK_SQL = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
_READ_BY_KEY_SQL = """
SELECT f.workspace_id, f.feedback_id, f.session_id, f.rating,
       f.corrected_meaning, f.corrected_sql, f.request_fingerprint, f.created_at,
       f.source_id, f.candidate_fingerprint, f.catalog_version,
       f.semantic_version, f.policy_version, f.audit_recorded,
       r.review_id, r.status
FROM app_metadata.feedback AS f
LEFT JOIN app_metadata.review_candidates AS r ON r.feedback_id = f.feedback_id
WHERE f.workspace_id = %s AND f.key_hash = %s
"""
_INSERT_FEEDBACK_SQL = """
INSERT INTO app_metadata.feedback (
    feedback_id, workspace_id, session_id, rating, corrected_meaning,
    corrected_sql, key_hash, request_fingerprint, created_at,
    source_id, candidate_fingerprint, catalog_version, semantic_version,
    policy_version, audit_recorded
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE)
"""
_INSERT_REVIEW_SQL = """
INSERT INTO app_metadata.review_candidates (
    review_id, workspace_id, feedback_id, session_id, corrected_meaning,
    corrected_sql, status, created_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""
_LIST_PENDING_SQL = """
SELECT review_id, feedback_id, session_id, corrected_meaning, corrected_sql, status
FROM app_metadata.review_candidates
WHERE workspace_id = %s AND status = 'pending'
ORDER BY created_at, review_id
"""
_MARK_AUDITED_SQL = """
UPDATE app_metadata.feedback
SET audit_recorded = TRUE
WHERE workspace_id = %s AND feedback_id = %s
RETURNING feedback_id
"""
_LIST_UNAUDITED_SQL = """
SELECT f.workspace_id, f.feedback_id, f.session_id, f.rating,
       f.corrected_meaning, f.corrected_sql, f.request_fingerprint, f.created_at,
       f.source_id, f.candidate_fingerprint, f.catalog_version,
       f.semantic_version, f.policy_version, f.audit_recorded,
       r.review_id, r.status
FROM app_metadata.feedback AS f
LEFT JOIN app_metadata.review_candidates AS r ON r.feedback_id = f.feedback_id
WHERE f.audit_recorded = FALSE
ORDER BY f.created_at, f.feedback_id
"""


class PostgresFeedbackRepository:
    """Persist feedback atomically without promoting pending corrections."""

    def __init__(self, *, connection_factory: FeedbackConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def submit(
        self,
        submission: FeedbackSubmission,
        *,
        key_hash: str,
        request_fingerprint: str,
    ) -> FeedbackSubmission:
        """Create once per workspace/key or replay the identical stored submission."""

        async with self._connection_factory() as connection:
            await connection.execute(
                _LOCK_SQL,
                (f"feedback:{submission.workspace_id}:{key_hash}",),
            )
            cursor = await connection.execute(
                _READ_BY_KEY_SQL,
                (submission.workspace_id, key_hash),
            )
            existing = await cursor.fetchone()
            if existing is not None:
                stored, stored_fingerprint = _submission_from_row(existing, created=False)
                if stored_fingerprint != request_fingerprint:
                    raise FeedbackIdempotencyConflictError(
                        "Idempotency key is already bound to different feedback"
                    )
                return stored

            feedback = submission.feedback
            binding = submission.binding
            await connection.execute(
                _INSERT_FEEDBACK_SQL,
                (
                    feedback.feedback_id,
                    submission.workspace_id,
                    feedback.session_id,
                    feedback.rating.value,
                    feedback.corrected_meaning,
                    feedback.corrected_sql,
                    key_hash,
                    request_fingerprint,
                    submission.created_at,
                    binding.source_id if binding is not None else None,
                    binding.candidate_fingerprint if binding is not None else None,
                    binding.catalog_version if binding is not None else None,
                    binding.semantic_version if binding is not None else None,
                    binding.policy_version if binding is not None else None,
                ),
            )
            review = submission.review_candidate
            if review is not None:
                await connection.execute(
                    _INSERT_REVIEW_SQL,
                    (
                        review.review_id,
                        submission.workspace_id,
                        review.feedback_id,
                        review.session_id,
                        review.corrected_meaning,
                        review.corrected_sql,
                        review.status.value,
                        submission.created_at,
                    ),
                )
        return submission

    async def mark_audited(self, *, workspace_id: str, feedback_id: str) -> None:
        """Finalize feedback only after its deterministic audit events exist."""

        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _MARK_AUDITED_SQL,
                (workspace_id, feedback_id),
            )
            row = await cursor.fetchone()
        if row is None:
            raise LookupError("Feedback was not found in this workspace")

    async def list_pending(self, *, workspace_id: str) -> tuple[ReviewCandidate, ...]:
        """List only pending candidates within one workspace."""

        async with self._connection_factory() as connection:
            cursor = await connection.execute(_LIST_PENDING_SQL, (workspace_id,))
            rows = await cursor.fetchall()
        return tuple(_review_from_row(row) for row in rows)

    async def list_unaudited(self) -> tuple[FeedbackSubmission, ...]:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(_LIST_UNAUDITED_SQL)
            rows = await cursor.fetchall()
        return tuple(_submission_from_row(row, created=False)[0] for row in rows)


def _submission_from_row(
    row: tuple[object, ...],
    *,
    created: bool,
) -> tuple[FeedbackSubmission, str]:
    if len(row) != 16:
        raise RuntimeError("PostgreSQL feedback repository returned an invalid row")
    (
        workspace_id,
        feedback_id,
        session_id,
        rating,
        corrected_meaning,
        corrected_sql,
        request_fingerprint,
        created_at,
        source_id,
        candidate_fingerprint,
        catalog_version,
        semantic_version,
        policy_version,
        audit_recorded,
        review_id,
        review_status,
    ) = row
    required = (workspace_id, feedback_id, session_id, rating, request_fingerprint)
    optional = (
        corrected_meaning,
        corrected_sql,
        source_id,
        candidate_fingerprint,
        catalog_version,
        semantic_version,
        policy_version,
        review_id,
        review_status,
    )
    if (
        not all(isinstance(value, str) for value in required)
        or any(value is not None and not isinstance(value, str) for value in optional)
        or not isinstance(created_at, datetime)
        or not isinstance(audit_recorded, bool)
    ):
        raise RuntimeError("PostgreSQL feedback repository returned an invalid row")
    feedback = Feedback(
        feedback_id=cast(str, feedback_id),
        session_id=cast(str, session_id),
        rating=FeedbackRating(cast(str, rating)),
        corrected_meaning=cast(str | None, corrected_meaning),
        corrected_sql=cast(str | None, corrected_sql),
    )
    review = None
    if review_id is not None and review_status is not None:
        review = ReviewCandidate(
            review_id=cast(str, review_id),
            feedback_id=feedback.feedback_id,
            session_id=feedback.session_id,
            corrected_meaning=feedback.corrected_meaning,
            corrected_sql=feedback.corrected_sql,
            status=ReviewStatus(cast(str, review_status)),
        )
    binding_values = (
        source_id,
        candidate_fingerprint,
        catalog_version,
        semantic_version,
        policy_version,
    )
    binding = None
    if any(value is not None for value in binding_values):
        if not all(isinstance(value, str) for value in binding_values):
            raise RuntimeError("PostgreSQL feedback binding is incomplete")
        binding = CandidateBinding(
            source_id=cast(str, source_id),
            candidate_fingerprint=cast(str, candidate_fingerprint),
            catalog_version=cast(str, catalog_version),
            semantic_version=cast(str, semantic_version),
            policy_version=cast(str, policy_version),
        )
    return (
        FeedbackSubmission(
            workspace_id=cast(str, workspace_id),
            feedback=feedback,
            review_candidate=review,
            created_at=created_at,
            created=created,
            binding=binding,
            audit_recorded=audit_recorded,
        ),
        cast(str, request_fingerprint),
    )


def _review_from_row(row: tuple[object, ...]) -> ReviewCandidate:
    if len(row) != 6:
        raise RuntimeError("PostgreSQL review queue returned an invalid row")
    review_id, feedback_id, session_id, corrected_meaning, corrected_sql, status = row
    required = (review_id, feedback_id, session_id, status)
    if not all(isinstance(value, str) for value in required) or any(
        value is not None and not isinstance(value, str)
        for value in (corrected_meaning, corrected_sql)
    ):
        raise RuntimeError("PostgreSQL review queue returned an invalid row")
    return ReviewCandidate(
        review_id=cast(str, review_id),
        feedback_id=cast(str, feedback_id),
        session_id=cast(str, session_id),
        corrected_meaning=cast(str | None, corrected_meaning),
        corrected_sql=cast(str | None, corrected_sql),
        status=ReviewStatus(cast(str, status)),
    )


__all__ = [
    "AsyncFeedbackConnection",
    "FeedbackConnectionFactory",
    "PostgresFeedbackRepository",
]
