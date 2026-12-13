"""Versioned JSON codec for durable CSV source metadata."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from text_to_sql_api.application.contracts import RelationshipEvidence, StoredCsvFile
from text_to_sql_api.application.csv_sources import (
    CsvRelationshipProposal,
    CsvSourceFile,
    CsvSourceSnapshot,
)
from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    CatalogRelationship,
    DataCatalog,
    DataSource,
    DataSourceKind,
    SourceStatus,
)

type UploadPathResolver = Callable[[str, str], Path]


class _Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _SourcePayload(_Payload):
    source_id: str
    workspace_id: str
    kind: str
    dialect: str
    status: str
    credential_reference: str | None
    active_catalog_version: str | None


class _FieldPayload(_Payload):
    name: str
    data_type: str
    is_nullable: bool


class _RelationPayload(_Payload):
    name: str
    fields: list[_FieldPayload]
    primary_key: list[str]


class _RelationshipPayload(_Payload):
    relationship_id: str
    left_relation: str
    left_fields: list[str]
    right_relation: str
    right_fields: list[str]


class _CatalogPayload(_Payload):
    source_id: str
    version: str
    relations: list[_RelationPayload]
    relationships: list[_RelationshipPayload]
    sensitive_fields: list[str]


class _UploadPayload(_Payload):
    row_count: int | None = Field(default=None, ge=0)
    delimiter: str | None = None
    input_encoding: str = "utf-8"
    upload_id: str
    workspace_id: str
    original_name: str
    size_bytes: int = Field(ge=1)
    sha256_hex: str = Field(pattern=r"^[0-9a-f]{64}$")


class _FilePayload(_Payload):
    original_upload_id: str | None = None
    relation_name: str
    upload: _UploadPayload


class _ProposalPayload(_Payload):
    proposal_id: str
    left_relation: str
    left_field: str
    right_relation: str
    right_field: str
    evidence: RelationshipEvidence | None = None
    manual: bool = False


class _SnapshotPayload(_Payload):
    legacy_inference: bool = True
    schema_version: int
    source: _SourcePayload
    catalog: _CatalogPayload
    files: list[_FilePayload]
    relationship_proposals: list[_ProposalPayload]


def encode_csv_source_snapshot(snapshot: CsvSourceSnapshot) -> dict[str, Any]:
    """Encode structural source metadata without uploaded file contents or trusted paths."""

    payload = _SnapshotPayload(
        schema_version=1,
        legacy_inference=snapshot.legacy_inference,
        source=_SourcePayload(
            source_id=snapshot.source.source_id,
            workspace_id=snapshot.source.workspace_id,
            kind=snapshot.source.kind.value,
            dialect=snapshot.source.dialect,
            status=snapshot.source.status.value,
            credential_reference=snapshot.source.credential_reference,
            active_catalog_version=snapshot.source.active_catalog_version,
        ),
        catalog=_CatalogPayload(
            source_id=snapshot.catalog.source_id,
            version=snapshot.catalog.version,
            relations=[
                _RelationPayload(
                    name=relation.name,
                    fields=[
                        _FieldPayload(
                            name=field.name,
                            data_type=field.data_type,
                            is_nullable=field.is_nullable,
                        )
                        for field in relation.fields
                    ],
                    primary_key=list(relation.primary_key),
                )
                for relation in snapshot.catalog.relations
            ],
            relationships=[
                _RelationshipPayload(
                    relationship_id=relationship.relationship_id,
                    left_relation=relationship.left_relation,
                    left_fields=list(relationship.left_fields),
                    right_relation=relationship.right_relation,
                    right_fields=list(relationship.right_fields),
                )
                for relationship in snapshot.catalog.relationships
            ],
            sensitive_fields=sorted(snapshot.catalog.sensitive_fields),
        ),
        files=[
            _FilePayload(
                relation_name=source_file.relation_name,
                original_upload_id=source_file.original_upload_id,
                upload=_UploadPayload(
                    upload_id=source_file.upload.upload_id,
                    workspace_id=source_file.upload.workspace_id,
                    original_name=source_file.upload.original_name,
                    size_bytes=source_file.upload.size_bytes,
                    sha256_hex=source_file.upload.sha256_hex,
                    row_count=source_file.upload.row_count,
                    delimiter=source_file.upload.delimiter,
                    input_encoding=source_file.upload.input_encoding,
                ),
            )
            for source_file in snapshot.files
        ],
        relationship_proposals=[
            _ProposalPayload(
                proposal_id=proposal.proposal_id,
                left_relation=proposal.left_relation,
                left_field=proposal.left_field,
                right_relation=proposal.right_relation,
                right_field=proposal.right_field,
                evidence=proposal.evidence,
                manual=proposal.manual,
            )
            for proposal in snapshot.relationship_proposals
        ],
    )
    return payload.model_dump(mode="json")


def decode_csv_source_snapshot(
    payload: object,
    *,
    path_resolver: UploadPathResolver,
) -> CsvSourceSnapshot:
    """Decode structural metadata and reconstruct only application-owned file paths."""

    try:
        stored = _SnapshotPayload.model_validate(payload)
        if stored.schema_version != 1:
            raise ValueError("Unsupported CSV source snapshot schema version")
        source = DataSource(
            source_id=stored.source.source_id,
            workspace_id=stored.source.workspace_id,
            kind=DataSourceKind(stored.source.kind),
            dialect=stored.source.dialect,
            status=SourceStatus(stored.source.status),
            credential_reference=stored.source.credential_reference,
            active_catalog_version=stored.source.active_catalog_version,
        )
        catalog = DataCatalog(
            source_id=stored.catalog.source_id,
            version=stored.catalog.version,
            relations=tuple(
                CatalogRelation(
                    name=relation.name,
                    fields=tuple(
                        CatalogField(
                            name=field.name,
                            data_type=field.data_type,
                            is_nullable=field.is_nullable,
                        )
                        for field in relation.fields
                    ),
                    primary_key=tuple(relation.primary_key),
                )
                for relation in stored.catalog.relations
            ),
            relationships=tuple(
                CatalogRelationship(
                    relationship_id=relationship.relationship_id,
                    left_relation=relationship.left_relation,
                    left_fields=tuple(relationship.left_fields),
                    right_relation=relationship.right_relation,
                    right_fields=tuple(relationship.right_fields),
                )
                for relationship in stored.catalog.relationships
            ),
            sensitive_fields=frozenset(stored.catalog.sensitive_fields),
        )
        files = tuple(
            CsvSourceFile(
                relation_name=source_file.relation_name,
                original_upload_id=source_file.original_upload_id,
                upload=StoredCsvFile(
                    upload_id=source_file.upload.upload_id,
                    workspace_id=source_file.upload.workspace_id,
                    original_name=source_file.upload.original_name,
                    path=path_resolver(
                        source_file.upload.workspace_id,
                        source_file.upload.upload_id,
                    ),
                    size_bytes=source_file.upload.size_bytes,
                    sha256_hex=source_file.upload.sha256_hex,
                    row_count=source_file.upload.row_count,
                    delimiter=source_file.upload.delimiter,
                    input_encoding=source_file.upload.input_encoding,
                ),
            )
            for source_file in stored.files
        )
        proposals = tuple(
            CsvRelationshipProposal(
                **proposal.model_dump(exclude={"evidence"}), evidence=proposal.evidence
            )
            for proposal in stored.relationship_proposals
        )
        snapshot = CsvSourceSnapshot(
            source=source,
            catalog=catalog,
            files=files,
            relationship_proposals=proposals,
            legacy_inference=stored.legacy_inference,
        )
        _verify_snapshot(snapshot)
        return snapshot
    except (ValidationError, ValueError) as error:
        raise RuntimeError("Stored CSV Data Source snapshot is invalid") from error


def _verify_snapshot(snapshot: CsvSourceSnapshot) -> None:
    source = snapshot.source
    if source.kind is not DataSourceKind.CSV or source.credential_reference is not None:
        raise ValueError("Stored CSV source identity is invalid")
    if snapshot.catalog.source_id != source.source_id or not snapshot.files:
        raise ValueError("Stored CSV source bindings are invalid")
    if any(
        source_file.upload.workspace_id != source.workspace_id for source_file in snapshot.files
    ):
        raise ValueError("Stored CSV file workspace binding is invalid")
    relation_names = [source_file.relation_name for source_file in snapshot.files]
    upload_ids = [source_file.upload.upload_id for source_file in snapshot.files]
    if len(relation_names) != len(set(relation_names)) or len(upload_ids) != len(set(upload_ids)):
        raise ValueError("Stored CSV file bindings are duplicated")
    if source.status is SourceStatus.ACTIVE:
        if source.active_catalog_version != snapshot.catalog.version:
            raise ValueError("Stored active CSV catalog binding is invalid")
    elif source.active_catalog_version is not None:
        raise ValueError("Stored inactive CSV source has an active catalog binding")


__all__ = [
    "UploadPathResolver",
    "decode_csv_source_snapshot",
    "encode_csv_source_snapshot",
]
