"""CSV Data Source onboarding commands."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from tempfile import TemporaryFile
from typing import BinaryIO, Literal, cast

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from text_to_sql_api.application.contracts import ColumnProfile, RelationshipEvidence
from text_to_sql_api.application.csv_sources import CsvSourceService, CsvSourceSnapshot
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import InactiveSourceError

router = APIRouter(tags=["sources"])


class SourceResponse(BaseModel):
    source_id: str
    workspace_id: str
    kind: str
    dialect: str
    status: str


class CatalogFieldResponse(BaseModel):
    name: str
    data_type: str
    is_nullable: bool


class CatalogRelationResponse(BaseModel):
    name: str
    fields: list[CatalogFieldResponse]


class CatalogResponse(BaseModel):
    version: str
    relations: list[CatalogRelationResponse]
    relationship_count: int
    relationship_ids: list[str]


class UploadResponse(BaseModel):
    upload_id: str
    original_name: str
    size_bytes: int


class SourceFileResponse(BaseModel):
    table_id: str
    row_count: int | None
    delimiter: str | None
    input_encoding: str
    relation_name: str
    upload_id: str
    original_name: str
    size_bytes: int


class RelationshipProposalResponse(BaseModel):
    proposal_id: str
    left_relation: str
    left_field: str
    right_relation: str
    right_field: str
    evidence: RelationshipEvidence | None = None
    manual: bool = False


class CsvSourceResponse(BaseModel):
    source: SourceResponse
    catalog: CatalogResponse
    upload: UploadResponse
    files: list[SourceFileResponse]
    relationship_proposals: list[RelationshipProposalResponse]


class CatalogReviewRequest(BaseModel):
    workspace_id: str
    catalog_version: str
    approved_relationship_ids: list[str] = Field(default_factory=list)


class SourceDeletionRequest(BaseModel):
    workspace_id: str


class SourceDeletionResponse(BaseModel):
    source_id: str
    status: str
    audit_event_id: str


class RelationshipEdit(BaseModel):
    catalog_version: str
    reject: str | None = None
    fields: tuple[str, str, str, str] | None = None


@router.post("/workspaces/{workspace_id}/sources/{source_id}/relationships")
async def edit_relationship(
    workspace_id: str, source_id: str, command: RelationshipEdit, request: Request
) -> CsvSourceResponse:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        updated = await service.edit_relationship(
            workspace_id,
            source_id,
            command.catalog_version,
            reject=command.reject,
            fields=command.fields,
        )
        return _response_from(updated)
    except LookupError:
        raise HTTPException(404, "CSV collection unavailable") from None
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


class TableEdit(BaseModel):
    catalog_version: str
    name: str | None = None


@router.post("/workspaces/{workspace_id}/sources/{source_id}/tables/{table_id}/{action}")
async def edit_table(
    workspace_id: str,
    source_id: str,
    table_id: str,
    action: Literal["rename", "remove"],
    command: TableEdit,
    request: Request,
) -> CsvSourceResponse:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    if action == "rename" and command.name is None:
        raise HTTPException(422, "Enter a table name")
    try:
        snapshot = await service.change_table(
            workspace_id=workspace_id,
            source_id=source_id,
            table_id=table_id,
            version=command.catalog_version,
            name=command.name if action == "rename" else None,
        )
    except LookupError:
        raise HTTPException(404, "CSV table unavailable") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    return _response_from(snapshot)


@router.post("/workspaces/{workspace_id}/sources/{source_id}/tables/{table_id}/replacement/csv")
async def replace_table(
    workspace_id: str, source_id: str, table_id: str, version: str, request: Request
) -> CsvSourceResponse:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        result = await _stream_csv_upload(
            request=request,
            settings=cast(Settings, request.app.state.settings),
            operation=lambda name, size, content: service.change_table(
                workspace_id=workspace_id,
                source_id=source_id,
                table_id=table_id,
                version=version,
                replace_file=(name, request.headers.get("content-type"), size, content),
            ),
        )
    except LookupError:
        raise HTTPException(404, "CSV table unavailable") from None
    return _response_from(result)


@router.get("/workspaces/{workspace_id}/sources/{source_id}/files/{upload_id}/preview")
async def preview_import(
    workspace_id: str, source_id: str, upload_id: str, version: str, request: Request
) -> tuple[tuple[str, ...], ...]:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        return await service.preview_import(workspace_id, source_id, upload_id, version)
    except (LookupError, OSError):
        raise HTTPException(404, "CSV import file unavailable") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.get("/workspaces/{workspace_id}/sources/{source_id}/tables/{table_id}/profile")
async def column_profile(
    workspace_id: str, source_id: str, table_id: str, version: str, field: str, request: Request
) -> ColumnProfile:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        return await service.profile_column(workspace_id, source_id, version, table_id, field)
    except LookupError:
        raise HTTPException(404, "CSV field unavailable in this collection") from None
    except (ValueError, InactiveSourceError) as error:
        raise HTTPException(409, str(error)) from None


@router.get("/workspaces/{workspace_id}/sources", response_model=list[CsvSourceResponse])
async def list_csv_sources(workspace_id: str, request: Request) -> list[CsvSourceResponse]:
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    return [_response_from(snapshot) for snapshot in service.collections(workspace_id)]


@router.get("/sources/{source_id}/catalog", response_model=CsvSourceResponse)
async def read_catalog(
    source_id: str, workspace_id: str, request: Request, verify_uploads: bool = False
) -> CsvSourceResponse:
    """Return verified structural metadata only."""
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        snapshot = await service.read_catalog(
            workspace_id=workspace_id, source_id=source_id, verify_uploads=verify_uploads
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="Source not found") from None
    except InactiveSourceError:
        raise HTTPException(status_code=409, detail="Catalog unavailable for review") from None
    return _response_from(snapshot)


@router.post(
    "/workspaces/{workspace_id}/sources/csv",
    response_model=CsvSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_csv_source(workspace_id: str, request: Request) -> CsvSourceResponse:
    """Stream one CSV into a reviewing Data Source and return structural metadata."""

    settings = cast(Settings, request.app.state.settings)
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    snapshot = await _stream_csv_upload(
        request=request,
        settings=settings,
        operation=lambda submitted_filename, actual_length, content: service.upload_csv(
            workspace_id=workspace_id,
            submitted_filename=submitted_filename,
            content_type=request.headers.get("content-type"),
            content_length=actual_length,
            content=content,
        ),
    )
    return _response_from(snapshot)


@router.post(
    "/workspaces/{workspace_id}/sources/{source_id}/csv-files",
    response_model=CsvSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_csv_file(
    workspace_id: str,
    source_id: str,
    request: Request,
    version: str | None = None,
) -> CsvSourceResponse:
    """Add one file to a reviewing CSV collection and return new proposals."""

    settings = cast(Settings, request.app.state.settings)
    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        snapshot = await _stream_csv_upload(
            request=request,
            settings=settings,
            operation=lambda submitted_filename, actual_length, content: service.add_csv_file(
                workspace_id=workspace_id,
                source_id=source_id,
                submitted_filename=submitted_filename,
                content_type=request.headers.get("content-type"),
                content_length=actual_length,
                content=content,
                expected_version=version,
            ),
        )
    except LookupError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CSV Data Source was not found in this workspace",
        ) from None
    return _response_from(snapshot)


@router.post(
    "/sources/{source_id}/catalog/review",
    response_model=CsvSourceResponse,
)
async def review_csv_catalog(
    source_id: str,
    command: CatalogReviewRequest,
    request: Request,
) -> CsvSourceResponse:
    """Activate one exact CSV Data Source catalog after explicit review."""

    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        snapshot = await service.review_catalog(
            workspace_id=command.workspace_id,
            source_id=source_id,
            catalog_version=command.catalog_version,
            approved_relationship_ids=tuple(command.approved_relationship_ids),
        )
    except LookupError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CSV Data Source was not found in this workspace",
        ) from None
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from None
    return _response_from(snapshot)


@router.post(
    "/sources/{source_id}/deletion",
    response_model=SourceDeletionResponse,
)
async def delete_csv_source(
    source_id: str,
    command: SourceDeletionRequest,
    request: Request,
) -> SourceDeletionResponse:
    """Explicitly delete one CSV upload, derived adapter state, and record it."""

    service = cast(CsvSourceService, request.app.state.csv_source_service)
    try:
        event = await service.delete_source(
            workspace_id=command.workspace_id,
            source_id=source_id,
        )
    except LookupError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CSV Data Source was not found in this workspace",
        ) from None
    return SourceDeletionResponse(
        source_id=source_id,
        status="deleted",
        audit_event_id=event.event_id,
    )


def _declared_content_length(request: Request) -> int | None:
    raw_length = request.headers.get("content-length")
    if raw_length is None:
        return None
    try:
        content_length = int(raw_length)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content-Length must be an integer",
        ) from None
    if content_length < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content-Length must not be negative",
        )
    return content_length


async def _stream_csv_upload(
    *,
    request: Request,
    settings: Settings,
    operation: Callable[[str, int, BinaryIO], Awaitable[CsvSourceSnapshot]],
) -> CsvSourceSnapshot:
    submitted_filename = request.headers.get("x-filename")
    if not submitted_filename:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="CSV upload requires an X-Filename header",
        )
    declared_length = _declared_content_length(request)
    if declared_length is not None and declared_length > settings.csv_max_file_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV exceeds the configured size limit",
        )

    with TemporaryFile(mode="w+b") as buffered_upload:
        actual_length = 0
        async for chunk in request.stream():
            actual_length += len(chunk)
            if actual_length > settings.csv_max_file_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="CSV exceeds the configured size limit",
                )
            buffered_upload.write(chunk)
        buffered_upload.seek(0)
        try:
            return await operation(submitted_filename, actual_length, buffered_upload)
        except ValueError as error:
            detail = str(error)
            code = (
                status.HTTP_413_CONTENT_TOO_LARGE
                if "size limit" in detail
                else status.HTTP_422_UNPROCESSABLE_CONTENT
            )
            raise HTTPException(status_code=code, detail=detail) from None


def _response_from(snapshot: CsvSourceSnapshot) -> CsvSourceResponse:
    return CsvSourceResponse(
        source=SourceResponse(
            source_id=snapshot.source.source_id,
            workspace_id=snapshot.source.workspace_id,
            kind=snapshot.source.kind,
            dialect=snapshot.source.dialect,
            status=snapshot.source.status,
        ),
        catalog=CatalogResponse(
            version=snapshot.catalog.version,
            relations=[
                CatalogRelationResponse(
                    name=relation.name,
                    fields=[
                        CatalogFieldResponse(
                            name=field.name,
                            data_type=field.data_type,
                            is_nullable=field.is_nullable,
                        )
                        for field in relation.fields
                    ],
                )
                for relation in snapshot.catalog.relations
            ],
            relationship_count=len(snapshot.catalog.relationships),
            relationship_ids=sorted(snapshot.catalog.relationship_ids),
        ),
        upload=UploadResponse(
            upload_id=snapshot.upload.upload_id,
            original_name=snapshot.upload.original_name,
            size_bytes=snapshot.upload.size_bytes,
        ),
        files=[
            SourceFileResponse(
                relation_name=file.relation_name,
                table_id=file.table_id,
                upload_id=file.upload.upload_id,
                original_name=file.upload.original_name,
                size_bytes=file.upload.size_bytes,
                row_count=file.upload.row_count,
                delimiter=file.upload.delimiter,
                input_encoding=file.upload.input_encoding,
            )
            for file in snapshot.files
        ],
        relationship_proposals=[
            RelationshipProposalResponse(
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


__all__ = ["router"]
