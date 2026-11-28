"""Behavior tests for the CSV source onboarding application seam."""

import asyncio
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.application.contracts import (
    ExplainResult,
    HealthStatus,
    QueryLimits,
    QueryResult,
    SourceCapabilities,
    StoredCsvFile,
    ValidatedQuery,
)
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.domain import (
    AuditEvent,
    AuditEventKind,
    AuditTrail,
    CatalogField,
    CatalogRelation,
    DataCatalog,
    DataSourceKind,
    ExecutionAuthorization,
    InactiveSourceError,
    SourceStatus,
)


@pytest.mark.anyio
async def test_upload_csv_returns_a_reviewing_source_and_structural_catalog() -> None:
    file_store = StubCsvFileStore()
    adapter = StubCsvDataSource()
    service = CsvSourceService(
        file_store=file_store,
        adapter_factory=lambda **_: adapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )

    snapshot = await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    assert snapshot.source.source_id == "source-1"
    assert snapshot.source.workspace_id == "workspace-1"
    assert snapshot.source.kind is DataSourceKind.CSV
    assert snapshot.source.status is SourceStatus.REVIEWING
    assert snapshot.catalog.source_id == "source-1"
    assert snapshot.catalog.version == "catalog-v1"
    assert snapshot.catalog.relation_names == frozenset({"uploaded_data"})
    assert snapshot.upload.original_name == "sales.csv"
    assert file_store.saved_workspace_ids == ["workspace-1"]

    await service.review_catalog(
        workspace_id="workspace-1",
        source_id="source-1",
        catalog_version="catalog-v1",
    )
    with pytest.raises(ValueError, match="reviewing"):
        await service.add_csv_file(
            workspace_id="workspace-1",
            source_id="source-1",
            submitted_filename="customers.csv",
            content_type="text/csv",
            content_length=20,
            content=BytesIO(b"customer_id\n1\n"),
        )
    assert file_store.saved_workspace_ids == ["workspace-1"]


@pytest.mark.anyio
async def test_review_catalog_activates_the_exact_source_version() -> None:
    service = CsvSourceService(
        file_store=StubCsvFileStore(),
        adapter_factory=lambda **_: StubCsvDataSource(),
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    reviewed = await service.review_catalog(
        workspace_id="workspace-1",
        source_id="source-1",
        catalog_version="catalog-v1",
    )

    assert reviewed.source.status is SourceStatus.ACTIVE
    assert reviewed.source.active_catalog_version == "catalog-v1"
    assert (
        await service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v1",
        )
        == reviewed
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("workspace_id", "source_id", "catalog_version", "error_type"),
    [
        ("workspace-2", "source-1", "catalog-v1", LookupError),
        ("workspace-1", "source-2", "catalog-v1", LookupError),
        ("workspace-1", "source-1", "catalog-v2", ValueError),
    ],
)
async def test_review_catalog_rejects_mismatched_scope_or_version(
    workspace_id: str,
    source_id: str,
    catalog_version: str,
    error_type: type[Exception],
) -> None:
    service = CsvSourceService(
        file_store=StubCsvFileStore(),
        adapter_factory=lambda **_: StubCsvDataSource(),
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    with pytest.raises(error_type):
        await service.review_catalog(
            workspace_id=workspace_id,
            source_id=source_id,
            catalog_version=catalog_version,
        )


@pytest.mark.anyio
async def test_delete_source_removes_file_closes_adapter_and_records_audit() -> None:
    file_store = StubCsvFileStore()
    adapter = StubCsvDataSource()
    audit_store = StubAuditStore()
    service = CsvSourceService(
        file_store=file_store,
        adapter_factory=lambda **_: adapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
        audit_store=audit_store,
        audit_event_id_factory=lambda: "event-1",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    event = await service.delete_source(
        workspace_id="workspace-1",
        source_id="source-1",
    )

    assert file_store.deleted == [("workspace-1", "upload-1")]
    assert adapter.closed is True
    assert event.kind is AuditEventKind.SOURCE_DELETED
    assert event.source_id == "source-1"
    assert audit_store.events == [event]
    with pytest.raises(LookupError):
        service.resolve_active(workspace_id="workspace-1", source_id="source-1")


@pytest.mark.anyio
async def test_delete_source_does_not_reveal_cross_workspace_source() -> None:
    service = CsvSourceService(
        file_store=StubCsvFileStore(),
        adapter_factory=lambda **_: StubCsvDataSource(),
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
        audit_store=StubAuditStore(),
        audit_event_id_factory=lambda: "event-1",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    with pytest.raises(LookupError):
        await service.delete_source(workspace_id="workspace-2", source_id="source-1")


@pytest.mark.anyio
async def test_add_csv_file_proposes_then_approves_one_exact_relationship(
    tmp_path: Path,
) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
        audit_store=StubAuditStore(),
        audit_event_id_factory=lambda: "event-delete-collection",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="orders.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,net_revenue\n1,100\n2,75\n"),
    )

    reviewing = await service.add_csv_file(
        workspace_id="workspace-1",
        source_id="source-1",
        submitted_filename="customers.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,segment\n1,Enterprise\n2,SMB\n"),
    )

    assert reviewing.catalog.version == "catalog-v2"
    assert tuple(file.relation_name for file in reviewing.files) == (
        "uploaded_data",
        "customers",
    )
    assert reviewing.catalog.relation_names == frozenset({"uploaded_data", "customers"})
    assert reviewing.catalog.relationships == ()
    assert len(reviewing.relationship_proposals) == 1
    proposal = reviewing.relationship_proposals[0]
    assert proposal.left_relation == "customers"
    assert proposal.left_field == "customer_id"
    assert proposal.right_relation == "uploaded_data"
    assert proposal.right_field == "customer_id"

    active = await service.review_catalog(
        workspace_id="workspace-1",
        source_id="source-1",
        catalog_version="catalog-v2",
        approved_relationship_ids=(proposal.proposal_id,),
    )

    assert active.source.status is SourceStatus.ACTIVE
    assert active.catalog.relationship_ids == frozenset({proposal.proposal_id})

    repeated = await service.review_catalog(
        workspace_id="workspace-1",
        source_id="source-1",
        catalog_version="catalog-v2",
        approved_relationship_ids=(proposal.proposal_id,),
    )
    assert repeated == active

    with pytest.raises(ValueError, match="Active catalog version does not match"):
        await service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v2",
            approved_relationship_ids=(),
        )

    await service.delete_source(workspace_id="workspace-1", source_id="source-1")
    assert list((tmp_path / "uploads").rglob("*.csv")) == []


@pytest.mark.anyio
async def test_relationship_review_rejects_unknown_proposal_identifier(tmp_path: Path) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="orders.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,net_revenue\n1,100\n"),
    )
    await service.add_csv_file(
        workspace_id="workspace-1",
        source_id="source-1",
        submitted_filename="customers.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,segment\n1,Enterprise\n"),
    )

    with pytest.raises(ValueError, match="Unknown relationship proposals"):
        await service.review_catalog(
            workspace_id="workspace-1",
            source_id="source-1",
            catalog_version="catalog-v2",
            approved_relationship_ids=("invented-relationship",),
        )


@pytest.mark.anyio
async def test_add_csv_file_rejects_active_and_cross_workspace_sources_before_save() -> None:
    file_store = StubCsvFileStore()
    service = CsvSourceService(
        file_store=file_store,
        adapter_factory=lambda **_: StubCsvDataSource(),
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="orders.csv",
        content_type="text/csv",
        content_length=31,
        content=BytesIO(b"region,net_revenue\nNorth,1250\n"),
    )

    with pytest.raises(LookupError):
        await service.add_csv_file(
            workspace_id="workspace-2",
            source_id="source-1",
            submitted_filename="customers.csv",
            content_type="text/csv",
            content_length=20,
            content=BytesIO(b"customer_id\n1\n"),
        )
    assert file_store.saved_workspace_ids == ["workspace-1"]


@pytest.mark.anyio
async def test_catalog_review_cannot_race_an_in_progress_file_addition(
    tmp_path: Path,
) -> None:
    file_store = BlockingSecondSaveCsvFileStore(
        LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=iter(("upload-orders", "upload-customers")).__next__,
        )
    )
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    service = CsvSourceService(
        file_store=file_store,
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
    )

    try:
        await service.upload_csv(
            workspace_id="workspace-1",
            submitted_filename="orders.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(b"customer_id,net_revenue\n1,100\n"),
        )
        addition = asyncio.create_task(
            service.add_csv_file(
                workspace_id="workspace-1",
                source_id="source-1",
                submitted_filename="customers.csv",
                content_type="text/csv",
                content_length=None,
                content=BytesIO(b"customer_id,segment\n1,Enterprise\n"),
            )
        )
        await file_store.second_save_started.wait()
        stale_review = asyncio.create_task(
            service.review_catalog(
                workspace_id="workspace-1",
                source_id="source-1",
                catalog_version="catalog-v1",
            )
        )
        await asyncio.sleep(0)

        assert stale_review.done() is False

        file_store.allow_second_save.set()
        reviewing = await addition
        with pytest.raises(ValueError, match="Catalog version does not match"):
            await stale_review
        assert reviewing.source.status is SourceStatus.REVIEWING
        assert reviewing.catalog.version == "catalog-v2"
    finally:
        file_store.allow_second_save.set()
        await service.close()


@pytest.mark.anyio
async def test_multi_file_deletion_retries_after_a_partial_store_failure(
    tmp_path: Path,
) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    file_store = FailingOnceDeleteCsvFileStore(
        LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        )
    )
    audit_store = StubAuditStore()
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    service = CsvSourceService(
        file_store=file_store,
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
        audit_store=audit_store,
        audit_event_id_factory=lambda: "event-delete-collection",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )

    await service.upload_csv(
        workspace_id="workspace-1",
        submitted_filename="orders.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,net_revenue\n1,100\n"),
    )
    reviewing = await service.add_csv_file(
        workspace_id="workspace-1",
        source_id="source-1",
        submitted_filename="customers.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(b"customer_id,segment\n1,Enterprise\n"),
    )
    await service.review_catalog(
        workspace_id="workspace-1",
        source_id="source-1",
        catalog_version="catalog-v2",
        approved_relationship_ids=(reviewing.relationship_proposals[0].proposal_id,),
    )

    with pytest.raises(OSError, match="transient delete failure"):
        await service.delete_source(
            workspace_id="workspace-1",
            source_id="source-1",
        )
    with pytest.raises(InactiveSourceError, match="not active"):
        service.resolve_active(workspace_id="workspace-1", source_id="source-1")

    event = await service.delete_source(
        workspace_id="workspace-1",
        source_id="source-1",
    )

    assert event.event_id == "event-delete-collection"
    assert list((tmp_path / "uploads").rglob("*.csv")) == []
    assert len(audit_store.events) == 1


class StubCsvFileStore:
    def __init__(self) -> None:
        self.saved_workspace_ids: list[str] = []
        self.deleted: list[tuple[str, str]] = []

    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile:
        self.saved_workspace_ids.append(workspace_id)
        return StoredCsvFile(
            upload_id="upload-1",
            workspace_id=workspace_id,
            original_name=submitted_filename,
            path=Path("/private/workspace-1/upload-1.csv"),
            size_bytes=content_length or 0,
            sha256_hex="digest",
        )

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool:
        self.deleted.append((workspace_id, upload_id))
        return True

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path:
        return Path("/private") / workspace_id / f"{upload_id}.csv"


class BlockingSecondSaveCsvFileStore:
    def __init__(self, delegate: LocalCsvFileStore) -> None:
        self._delegate = delegate
        self._save_count = 0
        self.second_save_started = asyncio.Event()
        self.allow_second_save = asyncio.Event()

    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile:
        self._save_count += 1
        if self._save_count == 2:
            self.second_save_started.set()
            await self.allow_second_save.wait()
        return await self._delegate.save(
            workspace_id=workspace_id,
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=content_length,
            content=content,
        )

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool:
        return await self._delegate.delete(
            workspace_id=workspace_id,
            upload_id=upload_id,
        )

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path:
        return self._delegate.path_for(
            workspace_id=workspace_id,
            upload_id=upload_id,
        )


class FailingOnceDeleteCsvFileStore:
    def __init__(self, delegate: LocalCsvFileStore) -> None:
        self._delegate = delegate
        self._delete_calls = 0
        self._has_failed = False

    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile:
        return await self._delegate.save(
            workspace_id=workspace_id,
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=content_length,
            content=content,
        )

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool:
        self._delete_calls += 1
        if self._delete_calls == 2 and not self._has_failed:
            self._has_failed = True
            raise OSError("transient delete failure")
        return await self._delegate.delete(
            workspace_id=workspace_id,
            upload_id=upload_id,
        )

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path:
        return self._delegate.path_for(
            workspace_id=workspace_id,
            upload_id=upload_id,
        )


class StubCsvDataSource:
    def __init__(self) -> None:
        self.closed = False

    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(
            dialect="duckdb",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=False,
        )

    async def introspect(self) -> DataCatalog:
        return DataCatalog(
            source_id="source-1",
            version="catalog-v1",
            relations=(
                CatalogRelation(
                    name="uploaded_data",
                    fields=(CatalogField("region", "VARCHAR", False),),
                    primary_key=(),
                ),
            ),
            relationships=(),
            sensitive_fields=frozenset(),
        )

    async def explain(self, query: ValidatedQuery) -> ExplainResult:
        raise AssertionError("not used by onboarding")

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        raise AssertionError("not used by onboarding")

    async def healthcheck(self) -> HealthStatus:
        return HealthStatus(is_healthy=True, message="available")

    async def close(self) -> None:
        self.closed = True


class StubAuditStore:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def append(self, event: AuditEvent) -> None:
        self.events.append(event)

    async def read(self, *, workspace_id: str, session_id: str) -> AuditTrail:
        trail = AuditTrail.empty(session_id=session_id, workspace_id=workspace_id)
        for event in self.events:
            if event.session_id == session_id and event.workspace_id == workspace_id:
                trail = trail.append(event)
        return trail
