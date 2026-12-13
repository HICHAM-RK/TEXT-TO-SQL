"""Small provider-neutral interfaces at application seams."""

from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Protocol, runtime_checkable

from text_to_sql_api.application.contracts import (
    ColumnProfile,
    CommandClaim,
    CommandClaimDecision,
    CredentialMaterial,
    CredentialReference,
    Embedding,
    ExecutionClaim,
    ExecutionClaimDecision,
    ExplainResult,
    HealthStatus,
    IndexRecord,
    ModelResponse,
    ModelTask,
    ProgressEvent,
    ProgressEventDraft,
    QueryLimits,
    QueryResult,
    QueryResultPage,
    RelationshipEvidence,
    RetrievalQuery,
    SourceCapabilities,
    StoredCsvFile,
    ValidatedQuery,
)
from text_to_sql_api.domain import (
    AuditEvent,
    AuditTrail,
    DataCatalog,
    ExecutionAuthorization,
    QueryPlan,
    SQLCandidate,
    ValidationReport,
)
from text_to_sql_api.domain.evidence import EvidenceBundle


@runtime_checkable
class DataSource(Protocol):
    """Introspection, planning, and bounded read behavior for one source."""

    def capabilities(self) -> SourceCapabilities: ...

    async def introspect(self) -> DataCatalog: ...

    async def explain(self, query: ValidatedQuery) -> ExplainResult: ...

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult: ...

    async def healthcheck(self) -> HealthStatus: ...

    async def close(self) -> None: ...


@runtime_checkable
class ColumnProfiler(Protocol):
    async def profile_column(self, relation: str, field: str) -> ColumnProfile: ...


@runtime_checkable
class RelationshipProfiler(Protocol):
    async def compare_columns(
        self, left: str, left_field: str, right: str, right_field: str
    ) -> RelationshipEvidence: ...


@runtime_checkable
class CsvFileStore(Protocol):
    """Workspace-scoped persistence for validated local CSV uploads."""

    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile: ...

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool: ...

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path: ...


@runtime_checkable
class ModelProvider(Protocol):
    """Typed model task execution independent of a provider SDK."""

    async def complete(self, task: ModelTask) -> ModelResponse: ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Versioned text embedding independent of a provider SDK."""

    async def embed(self, texts: tuple[str, ...]) -> tuple[Embedding, ...]: ...


@runtime_checkable
class RetrievalStore(Protocol):
    """Workspace-scoped hybrid evidence storage and search."""

    async def upsert(self, records: tuple[IndexRecord, ...]) -> None: ...

    async def search(self, query: RetrievalQuery) -> EvidenceBundle: ...

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None: ...


@runtime_checkable
class CandidateValidator(Protocol):
    """Deterministically validate one candidate against its plan and catalog."""

    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport: ...


@runtime_checkable
class CredentialStore(Protocol):
    """Encrypted credential persistence behind opaque references."""

    async def put(
        self,
        source_id: str,
        credential: CredentialMaterial,
    ) -> CredentialReference: ...

    async def get(self, reference: CredentialReference) -> CredentialMaterial: ...

    async def delete(self, reference: CredentialReference) -> None: ...


@runtime_checkable
class AuditStore(Protocol):
    """Append and read privacy-shaped Query Session audit history."""

    async def append(self, event: AuditEvent) -> None: ...

    async def read(self, *, workspace_id: str, session_id: str) -> AuditTrail: ...


@runtime_checkable
class CommandClaimStore(Protocol):
    """Atomically retain hashed idempotency claims for state-changing commands."""

    async def claim(self, proposed: CommandClaim) -> CommandClaimDecision: ...

    async def list_unresolved(self) -> tuple[CommandClaim, ...]: ...

    async def mark_unknown(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        reconciled_at: datetime,
    ) -> CommandClaim: ...

    async def complete(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        completed_at: datetime,
    ) -> CommandClaim: ...

    async def reject(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        rejection_type: str,
        rejection_message: str,
        rejected_at: datetime,
    ) -> CommandClaim: ...


@runtime_checkable
class ExecutionClaimStore(Protocol):
    """Atomically retain hashed idempotency claims and sanitized outcomes."""

    async def claim(self, proposed: ExecutionClaim) -> ExecutionClaimDecision: ...

    async def mark_attempted(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        attempted_at: datetime,
    ) -> ExecutionClaim: ...

    async def list_unresolved(self) -> tuple[ExecutionClaim, ...]: ...

    async def mark_unknown(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        reconciled_at: datetime,
    ) -> ExecutionClaim: ...

    async def complete(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        execution_id: str,
        completed_at: datetime,
    ) -> ExecutionClaim: ...

    async def reject(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        rejection_type: str,
        rejection_message: str,
        rejected_at: datetime,
        execution_id: str | None = None,
    ) -> ExecutionClaim: ...


@runtime_checkable
class ProgressEventStore(Protocol):
    """Append and replay ordered, workspace-scoped progress events."""

    async def append(self, draft: ProgressEventDraft) -> ProgressEvent: ...

    async def read_after(
        self,
        *,
        workspace_id: str,
        session_id: str,
        after_event_id: int | None,
        limit: int,
    ) -> tuple[ProgressEvent, ...]: ...


@runtime_checkable
class ResultStore(Protocol):
    """Retain complete bounded results only in ephemeral application memory."""

    async def put(
        self,
        *,
        workspace_id: str,
        session_id: str,
        result: QueryResult,
    ) -> None: ...

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> QueryResult | None: ...

    async def page(
        self,
        *,
        workspace_id: str,
        session_id: str,
        offset: int,
        limit: int,
    ) -> QueryResultPage | None: ...

    async def delete(self, *, workspace_id: str, session_id: str) -> None: ...


__all__ = [
    "AuditStore",
    "CandidateValidator",
    "CommandClaimStore",
    "CredentialStore",
    "CsvFileStore",
    "DataSource",
    "EmbeddingProvider",
    "ExecutionClaimStore",
    "ModelProvider",
    "ProgressEventStore",
    "ResultStore",
    "RetrievalStore",
]
