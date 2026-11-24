"""Contract-shape tests for replaceable application ports."""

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
from text_to_sql_api.application.ports import (
    AuditStore,
    CredentialStore,
    DataSource,
    EmbeddingProvider,
    ModelProvider,
    RetrievalStore,
)
from text_to_sql_api.domain import AuditEvent, AuditTrail, DataCatalog, ExecutionAuthorization
from text_to_sql_api.domain.evidence import EvidenceBundle


class _DataSourceFake:
    def capabilities(self) -> SourceCapabilities:
        raise NotImplementedError

    async def introspect(self) -> DataCatalog:
        raise NotImplementedError

    async def explain(self, query: ValidatedQuery) -> ExplainResult:
        raise NotImplementedError

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        raise NotImplementedError

    async def healthcheck(self) -> HealthStatus:
        raise NotImplementedError


class _ModelProviderFake:
    async def complete(self, task: ModelTask) -> ModelResponse:
        raise NotImplementedError


class _EmbeddingProviderFake:
    async def embed(self, texts: tuple[str, ...]) -> tuple[Embedding, ...]:
        raise NotImplementedError


class _RetrievalStoreFake:
    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        raise NotImplementedError

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        raise NotImplementedError

    async def delete_owner_version(self, owner_id: str, version: str) -> None:
        raise NotImplementedError


class _CredentialStoreFake:
    async def put(
        self,
        source_id: str,
        credential: CredentialMaterial,
    ) -> CredentialReference:
        raise NotImplementedError

    async def get(self, reference: CredentialReference) -> CredentialMaterial:
        raise NotImplementedError

    async def delete(self, reference: CredentialReference) -> None:
        raise NotImplementedError


class _AuditStoreFake:
    async def append(self, event: AuditEvent) -> None:
        raise NotImplementedError

    async def read(self, session_id: str) -> AuditTrail:
        raise NotImplementedError


_DATA_SOURCE: DataSource = _DataSourceFake()
_MODEL_PROVIDER: ModelProvider = _ModelProviderFake()
_EMBEDDING_PROVIDER: EmbeddingProvider = _EmbeddingProviderFake()
_RETRIEVAL_STORE: RetrievalStore = _RetrievalStoreFake()
_CREDENTIAL_STORE: CredentialStore = _CredentialStoreFake()
_AUDIT_STORE: AuditStore = _AuditStoreFake()


def test_all_provider_seams_are_runtime_checkable_protocols() -> None:
    assert isinstance(_DATA_SOURCE, DataSource)
    assert isinstance(_MODEL_PROVIDER, ModelProvider)
    assert isinstance(_EMBEDDING_PROVIDER, EmbeddingProvider)
    assert isinstance(_RETRIEVAL_STORE, RetrievalStore)
    assert isinstance(_CREDENTIAL_STORE, CredentialStore)
    assert isinstance(_AUDIT_STORE, AuditStore)


def test_credential_material_never_reveals_its_value_in_debug_output() -> None:
    credential = CredentialMaterial("do-not-log-this-value")

    assert repr(credential) == "CredentialMaterial(<redacted>)"
