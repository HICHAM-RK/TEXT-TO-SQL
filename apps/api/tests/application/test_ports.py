"""Contract-shape tests for replaceable application ports."""

from pathlib import Path
from typing import BinaryIO

from text_to_sql_api.application.contracts import (
    CredentialMaterial,
    CredentialReference,
    Embedding,
    ExplainResult,
    HealthStatus,
    IndexRecord,
    ModelResponse,
    ModelTask,
    ModelUsage,
    QueryLimits,
    QueryResult,
    QueryResultPage,
    RetrievalQuery,
    SourceCapabilities,
    StoredCsvFile,
    ValidatedQuery,
)
from text_to_sql_api.application.ports import (
    AuditStore,
    CandidateValidator,
    CredentialStore,
    CsvFileStore,
    DataSource,
    EmbeddingProvider,
    ModelProvider,
    ResultStore,
    RetrievalStore,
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


class _DataSourceFake:
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            dialect="fixture",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=False,
        )

    async def introspect(self) -> DataCatalog:
        return DataCatalog(
            source_id="source-1",
            version="catalog-v1",
            relations=(),
            relationships=(),
            sensitive_fields=frozenset(),
        )

    async def explain(self, query: ValidatedQuery) -> ExplainResult:
        return ExplainResult(estimated_rows=0, estimated_bytes=None)

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        return QueryResult(columns=(), rows=(), is_truncated=False)

    async def healthcheck(self) -> HealthStatus:
        return HealthStatus(is_healthy=True, message="fixture")

    async def close(self) -> None:
        return None


class _ModelProviderFake:
    async def complete(self, task: ModelTask) -> ModelResponse:
        return ModelResponse(content=task.input_text, usage=ModelUsage(0, 0))


class _CsvFileStoreFake:
    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile:
        del content_type, content_length, content
        return StoredCsvFile(
            upload_id="upload-1",
            workspace_id=workspace_id,
            original_name=submitted_filename,
            path=Path("upload-1.csv"),
            size_bytes=0,
            sha256_hex="fixture",
        )

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool:
        del workspace_id, upload_id
        return False

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path:
        del workspace_id
        return Path(f"{upload_id}.csv")


class _EmbeddingProviderFake:
    async def embed(self, texts: tuple[str, ...]) -> tuple[Embedding, ...]:
        return tuple(Embedding(values=(), model_version="fixture") for _ in texts)


class _RetrievalStoreFake:
    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        del records

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        return EvidenceBundle(bundle_id="bundle-1", workspace_id=query.workspace_id, references=())

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        del workspace_id, owner_id, version


class _CandidateValidatorFake:
    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport:
        del plan, catalog
        return ValidationReport.passed_for(candidate, checks=("fixture",))


class _CredentialStoreFake:
    async def put(
        self,
        source_id: str,
        credential: CredentialMaterial,
    ) -> CredentialReference:
        del credential
        return CredentialReference(reference_id="credential-1", source_id=source_id)

    async def get(self, reference: CredentialReference) -> CredentialMaterial:
        del reference
        return CredentialMaterial("fixture")

    async def delete(self, reference: CredentialReference) -> None:
        del reference


class _AuditStoreFake:
    async def append(self, event: AuditEvent) -> None:
        del event

    async def read(self, *, workspace_id: str, session_id: str) -> AuditTrail:
        return AuditTrail.empty(session_id=session_id, workspace_id=workspace_id)


class _ResultStoreFake:
    async def put(
        self,
        *,
        workspace_id: str,
        session_id: str,
        result: QueryResult,
    ) -> None:
        del workspace_id, session_id, result

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> QueryResult | None:
        del workspace_id, session_id
        return None

    async def page(
        self,
        *,
        workspace_id: str,
        session_id: str,
        offset: int,
        limit: int,
    ) -> QueryResultPage | None:
        del workspace_id, session_id, offset, limit
        return None

    async def delete(self, *, workspace_id: str, session_id: str) -> None:
        del workspace_id, session_id


_DATA_SOURCE: DataSource = _DataSourceFake()
_CSV_FILE_STORE: CsvFileStore = _CsvFileStoreFake()
_MODEL_PROVIDER: ModelProvider = _ModelProviderFake()
_EMBEDDING_PROVIDER: EmbeddingProvider = _EmbeddingProviderFake()
_RETRIEVAL_STORE: RetrievalStore = _RetrievalStoreFake()
_CANDIDATE_VALIDATOR: CandidateValidator = _CandidateValidatorFake()
_CREDENTIAL_STORE: CredentialStore = _CredentialStoreFake()
_AUDIT_STORE: AuditStore = _AuditStoreFake()
_RESULT_STORE: ResultStore = _ResultStoreFake()


def test_all_provider_seams_are_runtime_checkable_protocols() -> None:
    assert isinstance(_DATA_SOURCE, DataSource)
    assert isinstance(_CSV_FILE_STORE, CsvFileStore)
    assert isinstance(_MODEL_PROVIDER, ModelProvider)
    assert isinstance(_EMBEDDING_PROVIDER, EmbeddingProvider)
    assert isinstance(_RETRIEVAL_STORE, RetrievalStore)
    assert isinstance(_CANDIDATE_VALIDATOR, CandidateValidator)
    assert isinstance(_CREDENTIAL_STORE, CredentialStore)
    assert isinstance(_AUDIT_STORE, AuditStore)
    assert isinstance(_RESULT_STORE, ResultStore)


def test_credential_material_never_reveals_its_value_in_debug_output() -> None:
    credential = CredentialMaterial("do-not-log-this-value")

    assert repr(credential) == "CredentialMaterial(<redacted>)"
