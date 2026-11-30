"""Process-local idempotent feedback and pending-review storage."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace

from text_to_sql_api.application.errors import FeedbackIdempotencyConflictError
from text_to_sql_api.application.feedback import FeedbackSubmission
from text_to_sql_api.domain import ReviewCandidate


@dataclass(frozen=True, slots=True)
class _StoredFeedback:
    submission: FeedbackSubmission
    request_fingerprint: str


class InMemoryFeedbackRepository:
    """Store feedback atomically by workspace and hashed idempotency key."""

    def __init__(self) -> None:
        self._submissions: dict[tuple[str, str], _StoredFeedback] = {}
        self._lock = asyncio.Lock()

    async def submit(
        self,
        submission: FeedbackSubmission,
        *,
        key_hash: str,
        request_fingerprint: str,
    ) -> FeedbackSubmission:
        key = (submission.workspace_id, key_hash)
        async with self._lock:
            existing = self._submissions.get(key)
            if existing is not None:
                if existing.request_fingerprint != request_fingerprint:
                    raise FeedbackIdempotencyConflictError(
                        "Idempotency key is already bound to different feedback"
                    )
                return replace(existing.submission, created=False)
            self._submissions[key] = _StoredFeedback(
                submission=submission,
                request_fingerprint=request_fingerprint,
            )
            return submission

    async def mark_audited(self, *, workspace_id: str, feedback_id: str) -> None:
        """Record that deterministic feedback audit events are durable."""

        async with self._lock:
            for key, stored in self._submissions.items():
                if key[0] == workspace_id and stored.submission.feedback.feedback_id == feedback_id:
                    self._submissions[key] = replace(
                        stored,
                        submission=replace(stored.submission, audit_recorded=True),
                    )
                    return
        raise LookupError("Feedback was not found in this workspace")

    async def list_pending(self, *, workspace_id: str) -> tuple[ReviewCandidate, ...]:
        async with self._lock:
            submissions = tuple(
                stored.submission
                for (owner_workspace_id, _), stored in self._submissions.items()
                if owner_workspace_id == workspace_id
            )
        return tuple(
            submission.review_candidate
            for submission in submissions
            if submission.review_candidate is not None
            and submission.review_candidate.status.value == "pending"
        )

    async def list_unaudited(self) -> tuple[FeedbackSubmission, ...]:
        async with self._lock:
            return tuple(
                replace(stored.submission, created=False)
                for stored in self._submissions.values()
                if not stored.submission.audit_recorded
            )


__all__ = ["InMemoryFeedbackRepository"]
