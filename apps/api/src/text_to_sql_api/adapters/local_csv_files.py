"""Secure local persistence for workspace-scoped CSV uploads."""

from __future__ import annotations

import asyncio
import codecs
import csv
import re
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from text_to_sql_api.application.contracts import StoredCsvFile
from text_to_sql_api.application.csv_format import csv_delimiter

_SAFE_SCOPE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/csv",
        "application/vnd.ms-excel",
        "text/csv",
        "text/plain",
    }
)
_READ_CHUNK_BYTES = 64 * 1024


class LocalCsvFileStore:
    """Own uploaded CSV files without trusting user-controlled paths."""

    def __init__(
        self,
        *,
        root: Path,
        max_file_bytes: int,
        max_rows: int = 1_000_000,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        if max_file_bytes <= 0:
            raise ValueError("CSV size limit must be positive")
        if max_rows < 1:
            raise ValueError("CSV row limit must be positive")
        self._max_rows = max_rows
        self._root = root.resolve()
        self._max_file_bytes = max_file_bytes
        self._id_factory = id_factory or (lambda: uuid4().hex)

    async def save(
        self,
        *,
        workspace_id: str,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
        content: BinaryIO,
    ) -> StoredCsvFile:
        """Validate and atomically persist one CSV using an application-generated name."""

        original_name = self._validate_submission(
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=content_length,
        )
        upload_id = self._id_factory()
        self._validate_scope_id(upload_id, label="upload")
        return await asyncio.to_thread(
            self._save_sync,
            workspace_id,
            upload_id,
            original_name,
            content,
        )

    async def delete(self, *, workspace_id: str, upload_id: str) -> bool:
        """Delete one exact application-owned file without crossing workspace scope."""

        target = self.path_for(workspace_id=workspace_id, upload_id=upload_id)
        return await asyncio.to_thread(self._delete_sync, target)

    def path_for(self, *, workspace_id: str, upload_id: str) -> Path:
        """Resolve an owned path after validating both generated scope identifiers."""

        self._validate_scope_id(workspace_id, label="workspace")
        self._validate_scope_id(upload_id, label="upload")
        workspace_path = self._root / workspace_id
        if workspace_path.exists() or workspace_path.is_symlink():
            if workspace_path.is_symlink():
                raise ValueError("Unsafe workspace path")
            resolved_workspace = workspace_path.resolve()
            if not resolved_workspace.is_relative_to(self._root):
                raise ValueError("Unsafe workspace path")
            workspace_path = resolved_workspace
        return workspace_path / f"{upload_id}.csv"

    def _save_sync(
        self,
        workspace_id: str,
        upload_id: str,
        original_name: str,
        content: BinaryIO,
    ) -> StoredCsvFile:
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
        workspace_path = self._prepare_workspace(workspace_id)
        target = self.path_for(workspace_id=workspace_id, upload_id=upload_id)
        temporary = workspace_path / f".{upload_id}.csv.part"
        if target.exists() or temporary.exists():
            raise ValueError("Generated upload identifier already exists")

        digest = sha256()
        size_bytes = 0
        input_bytes = 0
        encoding = "utf-8"
        decoder = None
        try:
            with temporary.open("xb") as destination:
                while True:
                    chunk = content.read(_READ_CHUNK_BYTES)
                    if input_bytes == 0 and chunk.startswith(
                        (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
                    ):
                        encoding = "utf-16"
                        decoder = codecs.getincrementaldecoder(encoding)()
                    input_bytes += len(chunk)
                    if input_bytes > self._max_file_bytes:
                        raise ValueError("CSV exceeds the configured size limit")
                    converted = (
                        decoder.decode(chunk, final=not chunk).encode("utf-8") if decoder else chunk
                    )
                    size_bytes += len(converted)
                    if size_bytes > self._max_file_bytes:
                        raise ValueError("Converted CSV exceeds the configured size limit")
                    digest.update(converted)
                    destination.write(converted)
                    if not chunk:
                        break
            if size_bytes == 0:
                raise ValueError("CSV file is empty")
            row_count, delimiter = self._validate_csv(temporary)
            temporary.rename(target)
        except UnicodeDecodeError:
            temporary.unlink(missing_ok=True)
            raise ValueError(
                "Invalid text encoding; export a UTF-8 or BOM-marked UTF-16 CSV"
            ) from None
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        return StoredCsvFile(
            upload_id=upload_id,
            workspace_id=workspace_id,
            original_name=original_name,
            path=target,
            size_bytes=size_bytes,
            sha256_hex=digest.hexdigest(),
            row_count=row_count,
            delimiter=delimiter,
            input_encoding=encoding,
        )

    def _prepare_workspace(self, workspace_id: str) -> Path:
        self._validate_scope_id(workspace_id, label="workspace")
        workspace_path = self._root / workspace_id
        workspace_path.mkdir(mode=0o700, exist_ok=True)
        if workspace_path.is_symlink():
            raise ValueError("Unsafe workspace path")
        resolved_workspace = workspace_path.resolve()
        if not resolved_workspace.is_relative_to(self._root):
            raise ValueError("Unsafe workspace path")
        return resolved_workspace

    def _validate_submission(
        self,
        *,
        submitted_filename: str,
        content_type: str | None,
        content_length: int | None,
    ) -> str:
        if not submitted_filename or "\x00" in submitted_filename:
            raise ValueError("CSV filename is invalid")
        if "/" in submitted_filename or "\\" in submitted_filename:
            raise ValueError("CSV filename must not contain path components")
        original_name = submitted_filename
        if Path(original_name).suffix.casefold() != ".csv":
            raise ValueError("CSV upload requires a .csv extension")
        if content_type is not None:
            media_type = content_type.partition(";")[0].strip().casefold()
            if media_type not in _ALLOWED_CONTENT_TYPES:
                raise ValueError("CSV upload has an unsupported content type")
        if content_length is not None:
            if content_length < 0:
                raise ValueError("CSV content length is invalid")
            if content_length > self._max_file_bytes:
                raise ValueError("CSV exceeds the configured size limit")
        return original_name[:255]

    def _validate_csv(self, path: Path) -> tuple[int, str]:
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as source:
                delimiter = csv_delimiter(path)
                rows = csv.reader(source, delimiter=delimiter, strict=True)
                header = next(rows)
                normalized_header = tuple(name.strip().casefold() for name in header)
                if not header or any(not name for name in normalized_header):
                    raise ValueError("CSV requires non-empty column names")
                if len(set(normalized_header)) != len(normalized_header):
                    raise ValueError("CSV column names must be unique")
                index = 0
                for index, row in enumerate(rows, start=1):
                    if index > self._max_rows:
                        raise ValueError(f"CSV exceeds configured row limit of {self._max_rows}")
                    if len(row) != len(header):
                        raise ValueError(
                            f"CSV record {index + 1}: expected {len(header)} columns, "
                            f"found {len(row)}"
                        )
                return index, delimiter
        except UnicodeDecodeError:
            raise ValueError("CSV must use UTF-8 encoding") from None
        except csv.Error:
            raise ValueError(
                "CSV quoting or field length is invalid; check the input file"
            ) from None
        except StopIteration:
            raise ValueError("CSV file is empty") from None

    @staticmethod
    def _delete_sync(target: Path) -> bool:
        try:
            target.unlink()
        except FileNotFoundError:
            return False
        return True

    @staticmethod
    def _validate_scope_id(value: str, *, label: str) -> None:
        if _SAFE_SCOPE_ID.fullmatch(value) is None:
            raise ValueError(f"Invalid {label} identifier")


__all__ = ["LocalCsvFileStore"]
