"""Core immutable domain entities and value objects."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from text_to_sql_api.domain.authorization import SourceStatus
from text_to_sql_api.domain.errors import InvalidTransitionError


@dataclass(frozen=True, slots=True)
class Workspace:
    """Private scope for sources, semantics, sessions, and audit history."""

    workspace_id: str
    name: str


class DataSourceKind(StrEnum):
    """Source kinds supported by version one."""

    CSV = "csv"
    POSTGRESQL = "postgresql"


_SOURCE_TRANSITIONS: dict[SourceStatus, frozenset[SourceStatus]] = {
    SourceStatus.DRAFT: frozenset({SourceStatus.REVIEWING}),
    SourceStatus.REVIEWING: frozenset({SourceStatus.DELETED}),
    SourceStatus.ACTIVE: frozenset({SourceStatus.DISABLED}),
    SourceStatus.DISABLED: frozenset({SourceStatus.DELETED}),
    SourceStatus.DELETED: frozenset(),
}


@dataclass(frozen=True, slots=True)
class DataSource:
    """Registered database or related CSV collection."""

    source_id: str
    workspace_id: str
    kind: DataSourceKind
    dialect: str
    status: SourceStatus
    credential_reference: str | None = None
    active_catalog_version: str | None = None

    @classmethod
    def create(
        cls,
        *,
        source_id: str,
        workspace_id: str,
        kind: DataSourceKind,
        dialect: str,
        credential_reference: str | None = None,
    ) -> DataSource:
        """Register a source in draft state."""

        return cls(
            source_id=source_id,
            workspace_id=workspace_id,
            kind=kind,
            dialect=dialect,
            status=SourceStatus.DRAFT,
            credential_reference=credential_reference,
        )

    def transition_to(self, next_status: SourceStatus) -> DataSource:
        """Follow the reviewed source lifecycle without skipping states."""

        if next_status not in _SOURCE_TRANSITIONS[self.status]:
            message = f"Cannot transition Data Source from {self.status} to {next_status}"
            raise InvalidTransitionError(message)
        return replace(
            self,
            status=next_status,
            credential_reference=(
                None if next_status is SourceStatus.DELETED else self.credential_reference
            ),
        )

    def for_catalog_review(self) -> DataSource:
        """A changed CSV catalog must be reviewed before another execution."""
        if self.kind != DataSourceKind.CSV or self.status not in (
            SourceStatus.ACTIVE,
            SourceStatus.REVIEWING,
        ):
            raise InvalidTransitionError("Source cannot accept a catalog revision")
        return replace(self, status=SourceStatus.REVIEWING, active_catalog_version=None)

    def activate(self, *, catalog_version: str) -> DataSource:
        """Activate a reviewed source against one explicit catalog version."""

        if self.status is not SourceStatus.REVIEWING:
            raise InvalidTransitionError("Only a reviewed Data Source can be activated")
        if not catalog_version:
            raise ValueError("An active Data Source requires a catalog version")
        return replace(
            self,
            status=SourceStatus.ACTIVE,
            active_catalog_version=catalog_version,
        )


class SemanticDefinitionStatus(StrEnum):
    """Review status of a versioned Semantic Definition set."""

    DRAFT = "draft"
    APPROVED = "approved"
    RETIRED = "retired"


@dataclass(frozen=True, slots=True)
class SemanticDefinitionSet:
    """One immutable version of business meaning."""

    definition_set_id: str
    workspace_id: str
    version: str
    status: SemanticDefinitionStatus
    approved_at: datetime | None = None

    @classmethod
    def create(
        cls,
        *,
        definition_set_id: str,
        workspace_id: str,
        version: str,
    ) -> SemanticDefinitionSet:
        """Create a draft that cannot yet influence retrieval."""

        return cls(
            definition_set_id=definition_set_id,
            workspace_id=workspace_id,
            version=version,
            status=SemanticDefinitionStatus.DRAFT,
        )

    @property
    def is_retrievable(self) -> bool:
        return self.status is SemanticDefinitionStatus.APPROVED

    def approve(self, *, approved_at: datetime) -> SemanticDefinitionSet:
        """Approve a draft once for retrieval and planning."""

        if self.status is not SemanticDefinitionStatus.DRAFT:
            raise InvalidTransitionError("Only a draft Semantic Definition set can be approved")
        return replace(
            self,
            status=SemanticDefinitionStatus.APPROVED,
            approved_at=approved_at,
        )


@dataclass(frozen=True, slots=True)
class Intent:
    """Displayable structured interpretation of a business question."""

    entities: tuple[str, ...]
    metrics: tuple[str, ...]
    dimensions: tuple[str, ...]
    filters: tuple[str, ...]
    time_scope: str | None
    expected_grain: str | None
    output_shape: str
    unresolved_terms: tuple[str, ...]


class ExecutionStatus(StrEnum):
    """Outcome state of one bounded Query Execution attempt."""

    ATTEMPTED = "attempted"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class QueryExecution:
    """Privacy-safe record of one approved execution attempt."""

    execution_id: str
    session_id: str
    source_id: str
    candidate_fingerprint: str
    started_at: datetime
    status: ExecutionStatus
    completed_at: datetime | None = None
    row_count: int | None = None
    duration_ms: int | None = None
    sanitized_error: str | None = None


@dataclass(frozen=True, slots=True)
class QueryResultSummary:
    """Result metadata retained without complete rows."""

    columns: tuple[str, ...]
    row_count: int
    is_truncated: bool
    display_summary: str
    export_reference: str | None = None


class FeedbackRating(StrEnum):
    """User judgment of a completed or blocked Query Session."""

    CORRECT = "correct"
    INCORRECT = "incorrect"
    NEEDS_CORRECTION = "needs_correction"


@dataclass(frozen=True, slots=True)
class Feedback:
    """User judgment and optional proposed correction."""

    feedback_id: str
    session_id: str
    rating: FeedbackRating
    corrected_meaning: str | None = None
    corrected_sql: str | None = None


class ReviewStatus(StrEnum):
    """Human-review status for a proposed learning artifact."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class ReviewCandidate:
    """Correction awaiting promotion to verified artifacts."""

    review_id: str
    feedback_id: str
    session_id: str
    corrected_meaning: str | None
    corrected_sql: str | None
    status: ReviewStatus

    @classmethod
    def from_feedback(cls, *, review_id: str, feedback: Feedback) -> ReviewCandidate:
        """Queue feedback without granting it retrieval influence."""

        return cls(
            review_id=review_id,
            feedback_id=feedback.feedback_id,
            session_id=feedback.session_id,
            corrected_meaning=feedback.corrected_meaning,
            corrected_sql=feedback.corrected_sql,
            status=ReviewStatus.PENDING,
        )

    @property
    def is_retrievable(self) -> bool:
        return self.status is ReviewStatus.APPROVED
