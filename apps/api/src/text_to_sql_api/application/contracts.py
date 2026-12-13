"""Provider-neutral values crossing application seams."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

from text_to_sql_api.domain import (
    ExecutionAuthorization,
    SQLCandidate,
    ValidationReport,
)
from text_to_sql_api.domain.evidence import EvidenceBundle, EvidenceKind

type ScalarValue = str | int | float | bool | date | datetime | Decimal | None
MAX_RETRIEVAL_RESULTS = 50
MAX_PROGRESS_EVENTS = 100
MAX_RESULT_PAGE_SIZE = 200


@dataclass(frozen=True, slots=True)
class RelationshipEvidence:
    left_non_null: int
    left_distinct: int
    right_non_null: int
    right_distinct: int
    shared_distinct: int


@dataclass(frozen=True, slots=True)
class ColumnProfile:
    rows_examined: int
    null_count: int
    distinct_non_null: int


@dataclass(frozen=True, slots=True)
class SourceCapabilities:
    """Behavior advertised by a Data Source adapter."""

    dialect: str
    supports_explain: bool
    supports_cancellation: bool
    supports_bytes_estimate: bool


@dataclass(frozen=True, slots=True)
class ValidatedQuery:
    """Candidate paired with its matching deterministic report."""

    candidate: SQLCandidate
    validation: ValidationReport


@dataclass(frozen=True, slots=True)
class ExplainResult:
    """Normalized non-executing source plan summary."""

    estimated_rows: int | None
    estimated_bytes: int | None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QueryLimits:
    """Resource limits applied independently of generated SQL."""

    timeout_seconds: float
    max_rows: int
    max_bytes: int | None = None


@dataclass(frozen=True, slots=True)
class QueryResult:
    """Bounded source result returned to the application layer."""

    columns: tuple[str, ...]
    rows: tuple[tuple[ScalarValue, ...], ...]
    is_truncated: bool


@dataclass(frozen=True, slots=True)
class QueryResultPage:
    """One bounded window over an ephemeral Query Execution result."""

    columns: tuple[str, ...]
    rows: tuple[tuple[ScalarValue, ...], ...]
    offset: int
    returned_count: int
    total_row_count: int
    has_more: bool


class ExecutionClaimStatus(StrEnum):
    """Durable outcome state for one idempotent execution command."""

    IN_FLIGHT = "in_flight"
    UNKNOWN = "unknown"
    COMPLETED = "completed"
    REJECTED = "rejected"


class CommandClaimStatus(StrEnum):
    """Durable state for one retry-safe non-execution command."""

    IN_FLIGHT = "in_flight"
    UNKNOWN = "unknown"
    COMPLETED = "completed"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class CommandClaim:
    """Privacy-safe binding between a hashed key and one state-changing command."""

    workspace_id: str
    key_hash: str
    request_fingerprint: str
    command_kind: str
    session_id: str
    status: CommandClaimStatus
    created_at: datetime
    updated_at: datetime
    rejection_type: str | None = None
    rejection_message: str | None = None


@dataclass(frozen=True, slots=True)
class CommandClaimDecision:
    """Atomic command-claim acquisition or replay decision."""

    claim: CommandClaim
    acquired: bool


@dataclass(frozen=True, slots=True)
class ExecutionClaim:
    """Privacy-safe binding between a hashed key and one execution command."""

    workspace_id: str
    key_hash: str
    request_fingerprint: str
    session_id: str
    status: ExecutionClaimStatus
    created_at: datetime
    updated_at: datetime
    execution_id: str | None = None
    rejection_type: str | None = None
    rejection_message: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionClaimDecision:
    """Atomic claim result distinguishing acquisition from an existing record."""

    claim: ExecutionClaim
    acquired: bool


class ProgressStage(StrEnum):
    """Safe workflow stage names exposed to clients."""

    UNDERSTAND = "understand"
    RETRIEVE = "retrieve"
    PLAN = "plan"
    VALIDATE = "validate"
    EXPLAIN = "explain"
    AWAIT_APPROVAL = "await_approval"
    EXECUTE = "execute"


class ProgressStatus(StrEnum):
    """Allow-listed client-visible status for a progress event."""

    STARTED = "started"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    UNKNOWN = "unknown"
    AWAITING_APPROVAL = "awaiting_approval"


@dataclass(frozen=True, slots=True)
class ProgressEventDraft:
    """Privacy-shaped progress event awaiting an ordered store identifier."""

    workspace_id: str
    session_id: str
    stage: ProgressStage
    status: ProgressStatus
    display_message: str
    occurred_at: datetime
    artifact_reference: str | None = None


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """Persisted ordered progress event safe for SSE replay."""

    event_id: int
    workspace_id: str
    session_id: str
    stage: ProgressStage
    status: ProgressStatus
    display_message: str
    occurred_at: datetime
    artifact_reference: str | None = None


@dataclass(frozen=True, slots=True)
class HealthStatus:
    """Sanitized adapter health outcome."""

    is_healthy: bool
    message: str


@dataclass(frozen=True, slots=True)
class StoredCsvFile:
    """Metadata for one application-owned, workspace-scoped CSV upload."""

    upload_id: str
    workspace_id: str
    original_name: str
    path: Path
    size_bytes: int
    sha256_hex: str
    row_count: int | None = None
    delimiter: str | None = None
    input_encoding: str = "utf-8"


@dataclass(frozen=True, slots=True)
class ModelTask:
    """Structured, provider-neutral model request."""

    task_name: str
    input_text: str
    evidence: EvidenceBundle
    output_contract: str
    output_type: type[BaseModel]


@dataclass(frozen=True, slots=True)
class ModelUsage:
    """Provider-normalized model usage metadata."""

    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """Structured model output pending boundary validation."""

    content: str
    usage: ModelUsage
    provider_request_id: str | None = None


@dataclass(frozen=True, slots=True)
class Embedding:
    """One versioned provider-neutral embedding vector."""

    values: tuple[float, ...]
    model_version: str


@dataclass(frozen=True, slots=True)
class IndexRecord:
    """Classified content eligible for retrieval indexing."""

    record_id: str
    workspace_id: str
    owner_id: str
    owner_version: str
    kind: EvidenceKind
    content: str
    metadata: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class RetrievalQuery:
    """Workspace-scoped hybrid retrieval request."""

    workspace_id: str
    text: str
    limit: int
    kinds: frozenset[EvidenceKind] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True, repr=False)
class CredentialMaterial:
    """Secret material whose representation is always redacted."""

    _value: str

    def reveal(self) -> str:
        """Reveal the value only at an authorized adapter boundary."""

        return self._value

    def __repr__(self) -> str:
        return "CredentialMaterial(<redacted>)"


@dataclass(frozen=True, slots=True)
class CredentialReference:
    """Opaque durable reference to encrypted credential material."""

    reference_id: str
    source_id: str


__all__ = [
    "CommandClaim",
    "CommandClaimDecision",
    "CommandClaimStatus",
    "CredentialMaterial",
    "CredentialReference",
    "Embedding",
    "ExecutionClaim",
    "ExecutionClaimDecision",
    "ExecutionClaimStatus",
    "ExecutionAuthorization",
    "ExplainResult",
    "HealthStatus",
    "IndexRecord",
    "MAX_PROGRESS_EVENTS",
    "MAX_RESULT_PAGE_SIZE",
    "MAX_RETRIEVAL_RESULTS",
    "ModelResponse",
    "ModelTask",
    "ModelUsage",
    "ProgressEvent",
    "ProgressEventDraft",
    "ProgressStage",
    "ProgressStatus",
    "QueryLimits",
    "QueryResult",
    "QueryResultPage",
    "RetrievalQuery",
    "SourceCapabilities",
    "ScalarValue",
    "StoredCsvFile",
    "ValidatedQuery",
]
