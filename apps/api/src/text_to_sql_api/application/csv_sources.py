"""CSV Data Source onboarding use cases."""

from __future__ import annotations

import asyncio
import hashlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Protocol

from text_to_sql_api.application.contracts import ColumnProfile, RelationshipEvidence, StoredCsvFile
from text_to_sql_api.application.csv_format import import_sample
from text_to_sql_api.application.ports import (
    AuditStore,
    ColumnProfiler,
    CsvFileStore,
    RelationshipProfiler,
)
from text_to_sql_api.application.ports import DataSource as DataSourcePort
from text_to_sql_api.domain import (
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    CatalogRelationship,
    DataCatalog,
    DataSourceKind,
    InactiveSourceError,
    SourceStatus,
)
from text_to_sql_api.domain import (
    DataSource as RegisteredDataSource,
)


class CsvAdapterFactory(Protocol):
    """Composition-root factory for one managed CSV Data Source adapter."""

    def __call__(
        self,
        *,
        source_id: str,
        catalog_version: str,
        tables: Mapping[str, Path],
        sensitive_fields: frozenset[str],
    ) -> DataSourcePort: ...


@dataclass(frozen=True, slots=True)
class CsvSourceRecord:
    """One durable CSV source snapshot with an optimistic version."""

    snapshot: CsvSourceSnapshot
    version: int


class CsvSourceRepository(Protocol):
    """Persist CSV source metadata without storing uploaded file contents."""

    async def create(
        self,
        snapshot: CsvSourceSnapshot,
        *,
        created_at: datetime,
    ) -> CsvSourceRecord: ...

    async def save(
        self,
        snapshot: CsvSourceSnapshot,
        *,
        expected_version: int,
        updated_at: datetime,
    ) -> CsvSourceRecord: ...

    async def list_all(self) -> tuple[CsvSourceRecord, ...]: ...

    async def delete(self, *, workspace_id: str, source_id: str) -> None: ...


@dataclass(frozen=True, slots=True)
class CsvSourceSnapshot:
    """Structural CSV onboarding state safe to expose through an API."""

    source: RegisteredDataSource
    catalog: DataCatalog
    files: tuple[CsvSourceFile, ...]
    relationship_proposals: tuple[CsvRelationshipProposal, ...]
    legacy_inference: bool = False

    @property
    def upload(self) -> StoredCsvFile:
        """Return the first upload for compatibility with the single-file slice."""

        return self.files[0].upload


@dataclass(frozen=True, slots=True)
class CsvSourceFile:
    """One uploaded file and its application-owned relation name."""

    relation_name: str
    upload: StoredCsvFile

    original_upload_id: str | None = None

    @property
    def table_id(self) -> str:
        return self.original_upload_id or self.upload.upload_id


@dataclass(frozen=True, slots=True)
class CsvRelationshipProposal:
    """Unapproved structural join candidate that requires explicit review."""

    proposal_id: str
    left_relation: str
    left_field: str
    right_relation: str
    right_field: str
    evidence: RelationshipEvidence | None = None
    manual: bool = False

    def approve(self) -> CatalogRelationship:
        return CatalogRelationship(
            relationship_id=self.proposal_id,
            left_relation=self.left_relation,
            left_fields=(self.left_field,),
            right_relation=self.right_relation,
            right_fields=(self.right_field,),
        )


@dataclass(frozen=True, slots=True)
class ActiveCsvSource:
    """One workspace-owned active CSV source and its managed adapter."""

    snapshot: CsvSourceSnapshot
    adapter: DataSourcePort


@dataclass(slots=True)
class _CsvSourceEntry:
    snapshot: CsvSourceSnapshot
    adapter: DataSourcePort
    mutation_lock: asyncio.Lock
    version: int
    is_deleting: bool = False


class CsvSourceService:
    """Coordinate CSV persistence, introspection, and source lifecycle state."""

    def __init__(
        self,
        *,
        file_store: CsvFileStore,
        adapter_factory: CsvAdapterFactory,
        source_id_factory: Callable[[], str],
        catalog_version_factory: Callable[[], str],
        legacy_adapter_factory: CsvAdapterFactory | None = None,
        repository: CsvSourceRepository | None = None,
        audit_store: AuditStore | None = None,
        audit_event_id_factory: Callable[[], str] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._file_store = file_store
        self._legacy_adapter_factory = legacy_adapter_factory or adapter_factory
        self._adapter_factory = adapter_factory
        self._source_id_factory = source_id_factory
        self._catalog_version_factory = catalog_version_factory
        self._repository = repository
        self._audit_store = audit_store
        self._audit_event_id_factory = audit_event_id_factory
        self._clock = clock
        self._entries: dict[str, _CsvSourceEntry] = {}
        self._retired_adapters: list[DataSourcePort] = []

    async def restore(self) -> None:
        """Rebuild managed adapters from durable metadata and owned CSV files."""

        if self._repository is None:
            return
        if self._entries:
            raise RuntimeError("CSV Data Sources can only be restored into an empty service")
        restored: dict[str, _CsvSourceEntry] = {}
        try:
            for record in await self._repository.list_all():
                snapshot = record.snapshot
                source = snapshot.source
                if source.kind is not DataSourceKind.CSV or source.status is SourceStatus.DELETED:
                    raise RuntimeError("Stored CSV Data Source metadata is invalid")
                for source_file in snapshot.files:
                    await asyncio.to_thread(_verify_restored_upload, source_file.upload)
                factory = (
                    self._legacy_adapter_factory
                    if snapshot.legacy_inference
                    else self._adapter_factory
                )
                adapter = factory(
                    source_id=source.source_id,
                    catalog_version=snapshot.catalog.version,
                    tables={
                        source_file.relation_name: source_file.upload.path
                        for source_file in snapshot.files
                    },
                    sensitive_fields=snapshot.catalog.sensitive_fields,
                )
                try:
                    observed = await adapter.introspect()
                    _verify_restored_catalog(stored=snapshot.catalog, observed=observed)
                except Exception:
                    await adapter.close()
                    raise
                if source.source_id in restored:
                    await adapter.close()
                    raise RuntimeError("Stored CSV Data Source identifier is duplicated")
                restored[source.source_id] = _CsvSourceEntry(
                    snapshot=snapshot,
                    adapter=adapter,
                    mutation_lock=asyncio.Lock(),
                    version=record.version,
                )
        except Exception as error:
            for entry in restored.values():
                await entry.adapter.close()
            raise RuntimeError("Durable CSV Data Sources could not be restored") from error
        self._entries = restored

    async def close(self) -> None:
        """Release every managed source adapter owned by this service."""

        adapters = [entry.adapter for entry in self._entries.values()]
        adapters.extend(self._retired_adapters)
        self._entries.clear()
        self._retired_adapters.clear()
        failures: list[Exception] = []
        for adapter in adapters:
            try:
                await adapter.close()
            except Exception as error:
                self._retired_adapters.append(adapter)
                failures.append(error)
        if failures:
            raise ExceptionGroup("CSV adapters could not be closed", failures)

    async def upload_csv(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> CsvSourceSnapshot:
        """Persist and introspect one CSV into a reviewing Data Source."""

        relation_name = _relation_name_from(submitted_filename)
        source_id = self._source_id_factory()
        catalog_version = self._catalog_version_factory()
        if not source_id or source_id in self._entries:
            raise ValueError("Generated source identifier is invalid or already exists")
        if not catalog_version:
            raise ValueError("Generated catalog version is invalid")

        upload = await self._file_store.save(
            workspace_id=workspace_id,
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=content_length,
            content=content,
        )
        adapter = self._adapter_factory(
            source_id=source_id,
            catalog_version=catalog_version,
            tables={relation_name: upload.path},
            sensitive_fields=frozenset(),
        )
        try:
            catalog = await adapter.introspect()
            if catalog.source_id != source_id or catalog.version != catalog_version:
                raise ValueError("CSV adapter returned a mismatched Data Catalog")
        except Exception:
            await adapter.close()
            await self._file_store.delete(
                workspace_id=workspace_id,
                upload_id=upload.upload_id,
            )
            raise

        source = RegisteredDataSource.create(
            source_id=source_id,
            workspace_id=workspace_id,
            kind=DataSourceKind.CSV,
            dialect=adapter.capabilities().dialect,
        ).transition_to(SourceStatus.REVIEWING)
        snapshot = CsvSourceSnapshot(
            source=source,
            catalog=catalog,
            files=(CsvSourceFile(relation_name=relation_name, upload=upload),),
            relationship_proposals=(),
        )
        try:
            record = await self._create_record(snapshot)
        except Exception:
            await adapter.close()
            await self._file_store.delete(
                workspace_id=workspace_id,
                upload_id=upload.upload_id,
            )
            raise
        self._entries[source_id] = _CsvSourceEntry(
            snapshot=snapshot,
            adapter=adapter,
            mutation_lock=asyncio.Lock(),
            version=record.version,
        )
        return snapshot

    async def add_csv_file(
        self,
        *,
        workspace_id: str,
        source_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
        expected_version: str | None = None,
    ) -> CsvSourceSnapshot:
        """Add one file to a reviewing CSV collection and re-introspect it."""

        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        async with entry.mutation_lock:
            if self._entries.get(source_id) is not entry:
                raise LookupError("CSV Data Source was not found in this workspace")
            return await self._add_csv_file_locked(
                entry=entry,
                workspace_id=workspace_id,
                submitted_filename=submitted_filename,
                content_type=content_type,
                content_length=content_length,
                content=content,
                expected_version=expected_version,
            )

    async def _add_csv_file_locked(
        self,
        *,
        entry: _CsvSourceEntry,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
        expected_version: str | None = None,
    ) -> CsvSourceSnapshot:
        """Add a file while holding the source mutation lock."""

        if entry.is_deleting:
            raise ValueError("CSV Data Source is being deleted")
        if expected_version is not None and expected_version != entry.snapshot.catalog.version:
            raise ValueError("The collection changed. Reopen its current catalog.")
        if expected_version is None and entry.snapshot.source.status is not SourceStatus.REVIEWING:
            raise ValueError("CSV files can only be added while the source is reviewing")

        relation_name = _relation_name_from(submitted_filename)
        existing_names = {file.relation_name for file in entry.snapshot.files}
        if relation_name in existing_names:
            raise ValueError(f"CSV relation name already exists: {relation_name}")

        catalog_version = self._catalog_version_factory()
        if not catalog_version or catalog_version == entry.snapshot.catalog.version:
            raise ValueError("Re-introspection requires a new catalog version")
        upload = await self._file_store.save(
            workspace_id=workspace_id,
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=content_length,
            content=content,
        )
        if any(f.upload.sha256_hex == upload.sha256_hex for f in entry.snapshot.files):
            await self._file_store.delete(workspace_id=workspace_id, upload_id=upload.upload_id)
            raise ValueError("This file is already in the collection under another name")
        files = (*entry.snapshot.files, CsvSourceFile(relation_name, upload))
        try:
            return await self._publish_files(entry, files, catalog_version)
        except Exception:
            if not any(f.upload.upload_id == upload.upload_id for f in entry.snapshot.files):
                await self._file_store.delete(workspace_id=workspace_id, upload_id=upload.upload_id)
            raise

    async def _publish_files(
        self,
        entry: _CsvSourceEntry,
        files: tuple[CsvSourceFile, ...],
        version: str,
        proposals: tuple[CsvRelationshipProposal, ...] | None = None,
    ) -> CsvSourceSnapshot:
        """Publish only a fully introspected candidate under the caller's mutation lock."""
        old = entry.snapshot
        if not version or version == old.catalog.version:
            raise ValueError("Catalog revision requires a new version")
        adapter = self._adapter_factory(
            source_id=old.source.source_id,
            catalog_version=version,
            tables={file.relation_name: file.upload.path for file in files},
            sensitive_fields=old.catalog.sensitive_fields,
        )
        try:
            catalog = await adapter.introspect()
            if catalog.source_id != old.source.source_id or catalog.version != version:
                raise ValueError("CSV adapter returned a mismatched Data Catalog")
            updated = CsvSourceSnapshot(
                source=old.source.for_catalog_review(),
                catalog=catalog,
                files=files,
                relationship_proposals=proposals
                if proposals is not None
                else await _propose_relationships(catalog, adapter),
            )
            record = await self._save_record(entry=entry, snapshot=updated)
        except Exception:
            await adapter.close()
            raise
        previous = entry.adapter
        entry.adapter = adapter
        entry.snapshot = updated
        entry.version = record.version
        try:
            await previous.close()
        except Exception:
            # Publication is durable. Retry resource cleanup when the service closes.
            self._retired_adapters.append(previous)
        return updated

    async def change_table(
        self,
        *,
        workspace_id: str,
        source_id: str,
        table_id: str,
        version: str,
        name: str | None = None,
        replace_file: tuple[str, str | None, int, BinaryIO] | None = None,
    ) -> CsvSourceSnapshot:
        """Rename, replace, or remove a table from the exact selected collection revision."""
        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV collection unavailable")
        async with entry.mutation_lock:
            old = entry.snapshot
            if entry.is_deleting or self._entries.get(source_id) is not entry:
                raise LookupError("CSV collection unavailable")
            if old.catalog.version != version:
                raise ValueError("Collection changed. Reopen its current catalog before editing.")
            table = next((f for f in old.files if f.table_id == table_id), None)
            if table is None:
                raise LookupError("CSV table unavailable")
            if old.catalog.sensitive_fields:
                raise ValueError(
                    "Table edits require a fresh review of configured sensitive fields"
                )
            next_file: CsvSourceFile | None = None
            if name is not None:
                if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", name):
                    raise ValueError(
                        "Use lowercase letters, digits and underscores for SQL table names"
                    )
                if any(f.relation_name == name and f != table for f in old.files):
                    raise ValueError("A table already uses this SQL name")
                if name == table.relation_name:
                    return old
                next_file = replace(table, relation_name=name)
            elif replace_file is not None:
                filename, mime, length, content = replace_file
                upload = await self._file_store.save(
                    workspace_id=workspace_id,
                    submitted_filename=filename,
                    content_type=mime,
                    content_length=length,
                    content=content,
                )
                if any(f.upload.sha256_hex == upload.sha256_hex for f in old.files):
                    await self._file_store.delete(
                        workspace_id=workspace_id, upload_id=upload.upload_id
                    )
                    raise ValueError("Identical CSV data already exists in this collection")
                next_file = CsvSourceFile(table.relation_name, upload, table.table_id)
            elif len(old.files) == 1:
                raise ValueError("Delete the collection to remove its last table")
            files = tuple(
                next_file if f == table else f
                for f in old.files
                if f != table or next_file is not None
            )
            try:
                result = await self._publish_files(
                    entry, tuple(f for f in files if f is not None), self._catalog_version_factory()
                )
            except Exception:
                if replace_file is not None and next_file and next_file not in entry.snapshot.files:
                    await self._file_store.delete(
                        workspace_id=workspace_id, upload_id=next_file.upload.upload_id
                    )
                raise
            if name is None:
                await self._file_store.delete(
                    workspace_id=workspace_id, upload_id=table.upload.upload_id
                )
            return result

    async def edit_relationship(
        self,
        workspace: str,
        source_id: str,
        version: str,
        *,
        reject: str | None,
        fields: tuple[str, str, str, str] | None,
    ) -> CsvSourceSnapshot:
        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace:
            raise LookupError("CSV collection unavailable")
        async with entry.mutation_lock:
            current = entry.snapshot
            if entry.is_deleting or self._entries.get(source_id) is not entry:
                raise LookupError("CSV collection unavailable")
            if current.catalog.version != version:
                raise ValueError("Collection changed. Reopen the current catalog.")
            proposals = current.relationship_proposals
            if reject is not None:
                if fields or reject not in {p.proposal_id for p in proposals}:
                    raise ValueError("Choose one existing relationship to reject")
                proposals = tuple(p for p in proposals if p.proposal_id != reject)
            else:
                if fields is None:
                    raise ValueError("Choose two fields for this relationship")
                left, left_field, right, right_field = fields
                if left == right:
                    raise ValueError("Choose fields from two different tables")
                by_field = {
                    (r.name, f.name): f.data_type
                    for r in current.catalog.relations
                    for f in r.fields
                    if f"{r.name}.{f.name}" not in current.catalog.sensitive_fields
                }
                if (
                    (left, left_field) not in by_field
                    or (right, right_field) not in by_field
                    or by_field[left, left_field] != by_field[right, right_field]
                ):
                    raise ValueError("Choose available fields with matching types")
                if left > right:
                    left, left_field, right, right_field = right, right_field, left, left_field
                mapping = f"{left}.{left_field}->{right}.{right_field}"
                proposal_id = f"rel-{sha256(mapping.encode()).hexdigest()[:16]}"
                if any(p.proposal_id == proposal_id for p in proposals):
                    raise ValueError("This mapping already exists; review the existing proposal")
                if not isinstance(entry.adapter, RelationshipProfiler):
                    raise ValueError("Relationship profiling unavailable")
                evidence = await entry.adapter.compare_columns(left, left_field, right, right_field)
                proposals = (
                    *proposals,
                    CsvRelationshipProposal(
                        proposal_id, left, left_field, right, right_field, evidence, manual=True
                    ),
                )
            return await self._publish_files(
                entry, current.files, self._catalog_version_factory(), proposals
            )

    async def review_catalog(
        self,
        *,
        workspace_id: str,
        source_id: str,
        catalog_version: str,
        approved_relationship_ids: tuple[str, ...] = (),
    ) -> CsvSourceSnapshot:
        """Activate one exact reviewing source/catalog pair."""

        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        async with entry.mutation_lock:
            if self._entries.get(source_id) is not entry:
                raise LookupError("CSV Data Source was not found in this workspace")
            if entry.is_deleting:
                raise ValueError("CSV Data Source is being deleted")
            if entry.snapshot.catalog.version != catalog_version:
                raise ValueError("Catalog version does not match the current CSV Data Source")

            source = entry.snapshot.source
            if source.status is SourceStatus.ACTIVE:
                if (
                    source.active_catalog_version != catalog_version
                    or entry.snapshot.catalog.relationship_ids
                    != frozenset(approved_relationship_ids)
                ):
                    raise ValueError("Active catalog version does not match the review")
                return entry.snapshot

            proposals_by_id = {
                proposal.proposal_id: proposal for proposal in entry.snapshot.relationship_proposals
            }
            unknown_proposals = set(approved_relationship_ids).difference(proposals_by_id)
            if unknown_proposals:
                names = ", ".join(sorted(unknown_proposals))
                raise ValueError(f"Unknown relationship proposals: {names}")
            approved_relationships = tuple(
                proposals_by_id[proposal_id].approve() for proposal_id in approved_relationship_ids
            )
            approved_catalog = replace(
                entry.snapshot.catalog,
                relationships=approved_relationships,
            )

            reviewed = CsvSourceSnapshot(
                source=source.activate(catalog_version=catalog_version),
                catalog=approved_catalog,
                files=entry.snapshot.files,
                relationship_proposals=entry.snapshot.relationship_proposals,
                legacy_inference=entry.snapshot.legacy_inference,
            )
            record = await self._save_record(entry=entry, snapshot=reviewed)
            entry.snapshot = reviewed
            entry.version = record.version
            return reviewed

    def resolve_active(self, *, workspace_id: str, source_id: str) -> ActiveCsvSource:
        """Resolve one active source without exposing cross-workspace existence."""

        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        if entry.is_deleting or entry.snapshot.source.status is not SourceStatus.ACTIVE:
            raise InactiveSourceError("CSV Data Source is not active")
        return ActiveCsvSource(snapshot=entry.snapshot, adapter=entry.adapter)

    async def profile_column(
        self, workspace: str, source_id: str, version: str, table_id: str, field: str
    ) -> ColumnProfile:
        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace:
            raise LookupError("CSV collection unavailable")
        async with entry.mutation_lock:
            active = self.resolve_active(workspace_id=workspace, source_id=source_id)
            catalog = entry.snapshot.catalog
            if version != catalog.version:
                raise ValueError("Review the current catalog before profiling")
            table = next((f for f in entry.snapshot.files if f.table_id == table_id), None)
            if table is None:
                raise LookupError("CSV table unavailable")
            key = f"{table.relation_name}.{field}"
            relation = next(r for r in catalog.relations if r.name == table.relation_name)
            if field not in {f.name for f in relation.fields} or key in catalog.sensitive_fields:
                raise LookupError("CSV field unavailable")
            if not isinstance(active.adapter, ColumnProfiler):
                raise ValueError("This source does not support column counts")
            return await active.adapter.profile_column(table.relation_name, field)

    async def preview_import(
        self, workspace: str, source_id: str, upload_id: str, version: str
    ) -> tuple[tuple[str, ...], ...]:
        entry = self._entries.get(source_id)
        if not entry or entry.snapshot.source.workspace_id != workspace:
            raise LookupError("CSV collection unavailable")
        async with entry.mutation_lock:
            snapshot = entry.snapshot
            if (
                entry.is_deleting
                or snapshot.catalog.version != version
                or snapshot.source.status != SourceStatus.REVIEWING
            ):
                raise ValueError("Reopen the current import review to preview this file")
            for file in snapshot.files:
                if file.upload.upload_id == upload_id:
                    excluded = frozenset(
                        index
                        for relation in snapshot.catalog.relations
                        if relation.name == file.relation_name
                        for index, field in enumerate(relation.fields)
                        if f"{relation.name}.{field.name}" in snapshot.catalog.sensitive_fields
                    )
                    return await asyncio.to_thread(
                        import_sample, file.upload.path, file.upload.delimiter or ",", excluded
                    )
            raise LookupError("File unavailable in this collection")

    def collections(self, workspace_id: str) -> tuple[CsvSourceSnapshot, ...]:
        """Return structural metadata for collections owned by this workspace."""
        return tuple(
            entry.snapshot
            for entry in self._entries.values()
            if entry.snapshot.source.workspace_id == workspace_id and not entry.is_deleting
        )

    async def read_catalog(
        self, *, workspace_id: str, source_id: str, verify_uploads: bool = False
    ) -> CsvSourceSnapshot:
        """Check live structure against the approved catalog without changing approval."""
        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        async with entry.mutation_lock:
            active = self.resolve_active(workspace_id=workspace_id, source_id=source_id)
            try:
                if verify_uploads:
                    for source_file in active.snapshot.files:
                        await asyncio.to_thread(_verify_restored_upload, source_file.upload)
                observed = await active.adapter.introspect()
                _verify_restored_catalog(stored=active.snapshot.catalog, observed=observed)
            except Exception:
                raise InactiveSourceError("Catalog could not be verified") from None
            return active.snapshot

    async def delete_source(self, *, workspace_id: str, source_id: str) -> AuditEvent:
        """Delete one workspace-owned upload and append a privacy-shaped audit event."""

        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        if self._audit_store is None or self._audit_event_id_factory is None or self._clock is None:
            raise RuntimeError("CSV source deletion requires an Audit Store")
        async with entry.mutation_lock:
            if self._entries.get(source_id) is not entry:
                raise LookupError("CSV Data Source was not found in this workspace")
            entry.is_deleting = True
            source = entry.snapshot.source
            if source.status is SourceStatus.ACTIVE:
                source = source.transition_to(SourceStatus.DISABLED)
                entry.snapshot = replace(entry.snapshot, source=source)

            await entry.adapter.close()
            for file in entry.snapshot.files:
                await self._file_store.delete(
                    workspace_id=workspace_id,
                    upload_id=file.upload.upload_id,
                )

            source.transition_to(SourceStatus.DELETED)
            event = AuditEvent(
                event_id=self._audit_event_id_factory(),
                session_id=f"source:{source_id}",
                workspace_id=workspace_id,
                actor_type=AuditActorType.USER,
                kind=AuditEventKind.SOURCE_DELETED,
                occurred_at=self._clock(),
                source_id=source_id,
                candidate_fingerprint=None,
                catalog_version=entry.snapshot.catalog.version,
                semantic_version=None,
                policy_version=None,
                execution_id=None,
                status="deleted",
            )
            await self._audit_store.append(event)
            if self._repository is not None:
                await self._repository.delete(
                    workspace_id=workspace_id,
                    source_id=source_id,
                )
            del self._entries[source_id]
            return event

    async def _create_record(self, snapshot: CsvSourceSnapshot) -> CsvSourceRecord:
        if self._repository is None:
            return CsvSourceRecord(snapshot=snapshot, version=1)
        if self._clock is None:
            raise RuntimeError("Durable CSV source persistence requires a clock")
        return await self._repository.create(snapshot, created_at=self._clock())

    async def _save_record(
        self,
        *,
        entry: _CsvSourceEntry,
        snapshot: CsvSourceSnapshot,
    ) -> CsvSourceRecord:
        if self._repository is None:
            return CsvSourceRecord(snapshot=snapshot, version=entry.version + 1)
        if self._clock is None:
            raise RuntimeError("Durable CSV source persistence requires a clock")
        return await self._repository.save(
            snapshot,
            expected_version=entry.version,
            updated_at=self._clock(),
        )


__all__ = [
    "ActiveCsvSource",
    "CsvAdapterFactory",
    "CsvRelationshipProposal",
    "CsvSourceRecord",
    "CsvSourceRepository",
    "CsvSourceFile",
    "CsvSourceService",
    "CsvSourceSnapshot",
]


_UNSAFE_RELATION_CHARACTER = re.compile(r"[^a-z0-9_]+")


def _relation_name_from(submitted_filename: str) -> str:
    original_name = PurePosixPath(submitted_filename.replace("\\", "/")).name
    stem = Path(original_name).stem.casefold()
    normalized = _UNSAFE_RELATION_CHARACTER.sub("_", stem).strip("_") or "csv_file"
    if normalized[0].isdigit():
        normalized = f"file_{normalized}"
    return normalized[:63]


def _key_names(table: str, column: str) -> set[str]:
    name = column.casefold()
    names = {name}
    if name == "id":
        names.add(f"{table.casefold().removesuffix('s')}_id")
    if name.endswith("_id") and name.count("_") > 1:
        names.add("_".join(name.split("_")[-2:]))
    return names


async def _propose_relationships(
    catalog: DataCatalog, adapter: DataSourcePort
) -> tuple[CsvRelationshipProposal, ...]:
    if not isinstance(adapter, RelationshipProfiler):
        return ()
    proposals: list[CsvRelationshipProposal] = []
    comparisons = 0
    relations = sorted(catalog.relations, key=lambda relation: relation.name)
    for index, left in enumerate(relations):
        for right in relations[index + 1 :]:
            by_key: dict[str, set[str]] = {}
            right_fields = {f.name: f for f in right.fields}
            for peer in right.fields:
                for key in _key_names(right.name, peer.name):
                    by_key.setdefault(key, set()).add(peer.name)
            for field in sorted(left.fields, key=lambda f: f.name):
                matches = set().union(
                    *(by_key.get(k, set()) for k in _key_names(left.name, field.name))
                )
                for peer_name in sorted(matches):
                    peer = right_fields[peer_name]
                    if peer.data_type != field.data_type:
                        continue
                    left_key = f"{left.name}.{field.name}"
                    right_key = f"{right.name}.{peer.name}"
                    if {left_key, right_key} & catalog.sensitive_fields:
                        continue
                    if comparisons >= 64:
                        return tuple(proposals)
                    comparisons += 1
                    evidence = await adapter.compare_columns(
                        left.name, field.name, right.name, peer.name
                    )
                    if not evidence.shared_distinct or (
                        evidence.left_distinct < evidence.left_non_null
                        and evidence.right_distinct < evidence.right_non_null
                    ):
                        continue
                    mapping = f"{left_key}->{right_key}"
                    proposals.append(
                        CsvRelationshipProposal(
                            proposal_id=f"rel-{sha256(mapping.encode()).hexdigest()[:16]}",
                            left_relation=left.name,
                            left_field=field.name,
                            right_relation=right.name,
                            right_field=peer.name,
                            evidence=evidence,
                        )
                    )
    return tuple(proposals)


def _verify_restored_upload(upload: StoredCsvFile) -> None:
    try:
        stat = upload.path.stat()
    except OSError as error:
        raise RuntimeError("Stored CSV upload is unavailable") from error
    if not upload.path.is_file() or upload.path.is_symlink() or stat.st_size != upload.size_bytes:
        raise RuntimeError("Stored CSV upload metadata does not match its file")
    digest = hashlib.sha256()
    with upload.path.open("rb") as source:
        while chunk := source.read(64 * 1024):
            digest.update(chunk)
    if digest.hexdigest() != upload.sha256_hex:
        raise RuntimeError("Stored CSV upload failed its integrity check")


def _verify_restored_catalog(*, stored: DataCatalog, observed: DataCatalog) -> None:
    if (
        stored.source_id != observed.source_id
        or stored.version != observed.version
        or stored.relations != observed.relations
        or stored.sensitive_fields != observed.sensitive_fields
    ):
        raise RuntimeError("Stored CSV catalog no longer matches its owned files")
