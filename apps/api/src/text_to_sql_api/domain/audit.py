"""Append-only, privacy-shaped Audit Record values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from text_to_sql_api.domain.errors import (
    AuditSessionMismatchError,
    AuditWorkspaceMismatchError,
    DuplicateAuditEventError,
    OutOfOrderAuditEventError,
)


class AuditEventKind(StrEnum):
    """Material lifecycle events retained in an Audit Record."""

    CANDIDATE_CREATED = "candidate_created"
    VALIDATION_COMPLETED = "validation_completed"
    APPROVAL_GRANTED = "approval_granted"
    EXECUTION_BLOCKED = "execution_blocked"
    EXECUTION_ATTEMPTED = "execution_attempted"
    EXECUTION_SUCCEEDED = "execution_succeeded"
    EXECUTION_FAILED = "execution_failed"
    EXECUTION_OUTCOME_UNKNOWN = "execution_outcome_unknown"
    FEEDBACK_SUBMITTED = "feedback_submitted"
    REVIEW_CANDIDATE_QUEUED = "review_candidate_queued"
    SOURCE_DELETED = "source_deleted"


class AuditActorType(StrEnum):
    """Allow-listed actor category responsible for a material event."""

    USER = "user"
    SYSTEM = "system"


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Allow-listed Audit Record event without arbitrary private payloads."""

    event_id: str
    session_id: str
    workspace_id: str
    actor_type: AuditActorType
    kind: AuditEventKind
    occurred_at: datetime
    source_id: str | None
    candidate_fingerprint: str | None
    catalog_version: str | None
    semantic_version: str | None
    policy_version: str | None
    execution_id: str | None
    status: str


@dataclass(frozen=True, slots=True)
class AuditTrail:
    """Immutable event sequence for one Query Session."""

    session_id: str
    workspace_id: str
    events: tuple[AuditEvent, ...]

    @classmethod
    def empty(cls, *, session_id: str, workspace_id: str) -> AuditTrail:
        """Create an empty Audit Record for one Query Session."""

        return cls(session_id=session_id, workspace_id=workspace_id, events=())

    def append(self, event: AuditEvent) -> AuditTrail:
        """Return a new history with one chronologically valid unique event."""

        if event.session_id != self.session_id:
            raise AuditSessionMismatchError("Audit Event belongs to a different Query Session")
        if event.workspace_id != self.workspace_id:
            raise AuditWorkspaceMismatchError("Audit Event belongs to a different workspace")
        if any(existing.event_id == event.event_id for existing in self.events):
            raise DuplicateAuditEventError(f"Duplicate Audit Event: {event.event_id}")
        if self.events and event.occurred_at < self.events[-1].occurred_at:
            raise OutOfOrderAuditEventError("Audit Events must be appended in time order")
        return AuditTrail(
            session_id=self.session_id,
            workspace_id=self.workspace_id,
            events=(*self.events, event),
        )
