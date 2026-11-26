"""User-safe typed values emitted by the fixed workflow."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from text_to_sql_api.domain import (
    EvidenceBundle,
    Intent,
    QueryPlan,
    QuerySession,
    SQLCandidate,
    ValidationReport,
)


class WorkflowStage(StrEnum):
    """Visible stages in the fixed query workflow."""

    UNDERSTAND = "understand"
    RETRIEVE = "retrieve"
    PLAN = "plan"
    VALIDATE = "validate"
    EXPLAIN = "explain"
    AWAIT_APPROVAL = "await_approval"
    EXECUTE = "execute"


class WorkflowEventStatus(StrEnum):
    """Allow-listed status of one user-visible stage event."""

    STARTED = "started"
    COMPLETED = "completed"
    PAUSED = "paused"
    ABSTAINED = "abstained"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class WorkflowEvent:
    """Displayable progress without prompts, rows, or hidden reasoning."""

    event_id: str
    session_id: str
    stage: WorkflowStage
    status: WorkflowEventStatus
    message: str
    artifact_references: tuple[str, ...]
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class ClarificationExchange:
    """One focused workflow question and the user's recorded answer."""

    question: str
    answer: str


@dataclass(frozen=True, slots=True)
class WorkflowExplanation:
    """Displayable explanation of a deterministically validated candidate."""

    summary: str
    assumptions: tuple[str, ...]
    validation_summary: str


@dataclass(frozen=True, slots=True)
class WorkflowSnapshot:
    """Server-authoritative artifacts for the current workflow position."""

    question: str
    session: QuerySession
    intent: Intent | None
    clarification_question: str | None
    clarifications: tuple[ClarificationExchange, ...]
    abstention_reason: str | None
    evidence: EvidenceBundle | None
    plan: QueryPlan | None
    candidate: SQLCandidate | None
    validation: ValidationReport | None
    explanation: WorkflowExplanation | None
    events: tuple[WorkflowEvent, ...]
