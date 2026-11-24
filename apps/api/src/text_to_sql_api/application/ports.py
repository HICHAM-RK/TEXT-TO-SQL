"""Small provider-neutral interfaces at application seams."""

from typing import Protocol, runtime_checkable

from text_to_sql_api.application.contracts import (
    CredentialMaterial,
    CredentialReference,
    Embedding,
    ExplainResult,
    HealthStatus,
    IndexRecord,
    ModelResponse,
    ModelTask,
    QueryLimits,
    QueryResult,
    RetrievalQuery,
    SourceCapabilities,
    ValidatedQuery,
)
from text_to_sql_api.domain import AuditEvent, AuditTrail, DataCatalog, ExecutionAuthorization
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

    async def delete_owner_version(self, owner_id: str, version: str) -> None: ...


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

    async def read(self, session_id: str) -> AuditTrail: ...


__all__ = [
    "AuditStore",
    "CredentialStore",
    "DataSource",
    "EmbeddingProvider",
    "ModelProvider",
    "RetrievalStore",
]
