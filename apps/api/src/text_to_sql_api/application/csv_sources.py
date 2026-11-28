"""CSV Data Source onboarding use cases."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Protocol

from text_to_sql_api.application.contracts import StoredCsvFile
from text_to_sql_api.application.ports import AuditStore, CsvFileStore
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
class CsvSourceSnapshot:
    """Structural CSV onboarding state safe to expose through an API."""

    source: RegisteredDataSource
    catalog: DataCatalog
    files: tuple[CsvSourceFile, ...]
    relationship_proposals: tuple[CsvRelationshipProposal, ...]

    @property
    def upload(self) -> StoredCsvFile:
        """Return the first upload for compatibility with the single-file slice."""

        return self.files[0].upload


@dataclass(frozen=True, slots=True)
class CsvSourceFile:
    """One uploaded file and its application-owned relation name."""

    relation_name: str
    upload: StoredCsvFile


@dataclass(frozen=True, slots=True)
class CsvRelationshipProposal:
    """Unapproved structural join candidate that requires explicit review."""

    proposal_id: str
    left_relation: str
    left_field: str
    right_relation: str
    right_field: str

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
        audit_store: AuditStore | None = None,
        audit_event_id_factory: Callable[[], str] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._file_store = file_store
        self._adapter_factory = adapter_factory
        self._source_id_factory = source_id_factory
        self._catalog_version_factory = catalog_version_factory
        self._audit_store = audit_store
        self._audit_event_id_factory = audit_event_id_factory
        self._clock = clock
        self._entries: dict[str, _CsvSourceEntry] = {}

    async def close(self) -> None:
        """Release every managed source adapter owned by this service."""

        entries = tuple(self._entries.values())
        self._entries.clear()
        for entry in entries:
            await entry.adapter.close()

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
            tables={"uploaded_data": upload.path},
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
            files=(CsvSourceFile(relation_name="uploaded_data", upload=upload),),
            relationship_proposals=(),
        )
        self._entries[source_id] = _CsvSourceEntry(
            snapshot=snapshot,
            adapter=adapter,
            mutation_lock=asyncio.Lock(),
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
    ) -> CsvSourceSnapshot:
        """Add a file while holding the source mutation lock."""

        if entry.is_deleting:
            raise ValueError("CSV Data Source is being deleted")
        if entry.snapshot.source.status is not SourceStatus.REVIEWING:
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
        files = (*entry.snapshot.files, CsvSourceFile(relation_name, upload))
        adapter = self._adapter_factory(
            source_id=entry.snapshot.source.source_id,
            catalog_version=catalog_version,
            tables={file.relation_name: file.upload.path for file in files},
            sensitive_fields=entry.snapshot.catalog.sensitive_fields,
        )
        try:
            catalog = await adapter.introspect()
            if (
                catalog.source_id != entry.snapshot.source.source_id
                or catalog.version != catalog_version
            ):
                raise ValueError("CSV adapter returned a mismatched Data Catalog")
        except Exception:
            await adapter.close()
            await self._file_store.delete(
                workspace_id=workspace_id,
                upload_id=upload.upload_id,
            )
            raise

        proposals = _propose_relationships(catalog)
        await entry.adapter.close()
        entry.adapter = adapter
        entry.snapshot = CsvSourceSnapshot(
            source=entry.snapshot.source,
            catalog=catalog,
            files=files,
            relationship_proposals=proposals,
        )
        return entry.snapshot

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
            )
            entry.snapshot = reviewed
            return reviewed

    def resolve_active(self, *, workspace_id: str, source_id: str) -> ActiveCsvSource:
        """Resolve one active source without exposing cross-workspace existence."""

        entry = self._entries.get(source_id)
        if entry is None or entry.snapshot.source.workspace_id != workspace_id:
            raise LookupError("CSV Data Source was not found in this workspace")
        if entry.is_deleting or entry.snapshot.source.status is not SourceStatus.ACTIVE:
            raise InactiveSourceError("CSV Data Source is not active")
        return ActiveCsvSource(snapshot=entry.snapshot, adapter=entry.adapter)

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
            del self._entries[source_id]
            return event


__all__ = [
    "ActiveCsvSource",
    "CsvAdapterFactory",
    "CsvRelationshipProposal",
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


def _propose_relationships(
    catalog: DataCatalog,
) -> tuple[CsvRelationshipProposal, ...]:
    proposals: list[CsvRelationshipProposal] = []
    relations = sorted(catalog.relations, key=lambda relation: relation.name)
    for index, left in enumerate(relations):
        left_fields = {field.name for field in left.fields}
        for right in relations[index + 1 :]:
            right_fields = {field.name for field in right.fields}
            for field_name in sorted(left_fields.intersection(right_fields)):
                mapping = f"{left.name}.{field_name}->{right.name}.{field_name}"
                proposal_id = f"rel-{sha256(mapping.encode()).hexdigest()[:16]}"
                proposals.append(
                    CsvRelationshipProposal(
                        proposal_id=proposal_id,
                        left_relation=left.name,
                        left_field=field_name,
                        right_relation=right.name,
                        right_field=field_name,
                    )
                )
    return tuple(proposals)
