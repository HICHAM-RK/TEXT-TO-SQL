"""PostgreSQL persistence for durable CSV source metadata."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from pathlib import Path
from typing import Protocol

from psycopg.types.json import Jsonb

from text_to_sql_api.adapters.csv_source_codec import (
    UploadPathResolver,
    decode_csv_source_snapshot,
    encode_csv_source_snapshot,
)
from text_to_sql_api.application.csv_sources import (
    CsvSourceRecord,
    CsvSourceSnapshot,
)
from text_to_sql_api.application.errors import ConcurrentSourceUpdateError
from text_to_sql_api.application.ports import CsvFileStore


class AsyncCsvSourceCursor(Protocol):
    async def fetchone(self) -> tuple[object, ...] | None: ...

    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncCsvSourceConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncCsvSourceCursor: ...


type CsvSourceConnectionFactory = Callable[
    [], AbstractAsyncContextManager[AsyncCsvSourceConnection]
]

_CREATE_SQL = """
INSERT INTO app_metadata.csv_sources (
    source_id, workspace_id, status, catalog_version, snapshot,
    version, created_at, updated_at
)
VALUES (%s, %s, %s, %s, %s, 1, %s, %s)
ON CONFLICT (source_id) DO NOTHING
RETURNING snapshot, version
"""
_SAVE_SQL = """
UPDATE app_metadata.csv_sources
SET status = %s,
    catalog_version = %s,
    snapshot = %s,
    version = version + 1,
    updated_at = %s
WHERE workspace_id = %s AND source_id = %s AND version = %s
RETURNING snapshot, version
"""
_LIST_SQL = """
SELECT snapshot, version
FROM app_metadata.csv_sources
ORDER BY workspace_id, source_id
"""
_EXISTS_SQL = """
SELECT version
FROM app_metadata.csv_sources
WHERE workspace_id = %s AND source_id = %s
"""
_DELETE_SQL = """
DELETE FROM app_metadata.csv_sources
WHERE workspace_id = %s AND source_id = %s
RETURNING version
"""


class PostgresCsvSourceRepository:
    """Store versioned CSV source snapshots without uploaded file contents."""

    def __init__(
        self,
        *,
        connection_factory: CsvSourceConnectionFactory,
        path_resolver: UploadPathResolver,
    ) -> None:
        self._connection_factory = connection_factory
        self._path_resolver = path_resolver

    async def create(
        self,
        snapshot: CsvSourceSnapshot,
        *,
        created_at: datetime,
    ) -> CsvSourceRecord:
        source = snapshot.source
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _CREATE_SQL,
                (
                    source.source_id,
                    source.workspace_id,
                    source.status.value,
                    snapshot.catalog.version,
                    Jsonb(encode_csv_source_snapshot(snapshot)),
                    created_at,
                    created_at,
                ),
            )
            row = await cursor.fetchone()
        if row is None:
            raise ConcurrentSourceUpdateError("CSV Data Source already exists")
        return self._record_from_row(row)

    async def save(
        self,
        snapshot: CsvSourceSnapshot,
        *,
        expected_version: int,
        updated_at: datetime,
    ) -> CsvSourceRecord:
        if expected_version <= 0:
            raise ValueError("Expected CSV Data Source version must be positive")
        source = snapshot.source
        async with self._connection_factory() as connection:
            cursor = await connection.execute(
                _SAVE_SQL,
                (
                    source.status.value,
                    snapshot.catalog.version,
                    Jsonb(encode_csv_source_snapshot(snapshot)),
                    updated_at,
                    source.workspace_id,
                    source.source_id,
                    expected_version,
                ),
            )
            row = await cursor.fetchone()
            if row is not None:
                return self._record_from_row(row)
            exists_cursor = await connection.execute(
                _EXISTS_SQL,
                (source.workspace_id, source.source_id),
            )
            exists = await exists_cursor.fetchone()
        if exists is None:
            raise LookupError("CSV Data Source was not found in this workspace")
        raise ConcurrentSourceUpdateError("CSV Data Source changed concurrently")

    async def list_all(self) -> tuple[CsvSourceRecord, ...]:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(_LIST_SQL)
            rows = await cursor.fetchall()
        return tuple(self._record_from_row(row) for row in rows)

    async def delete(self, *, workspace_id: str, source_id: str) -> None:
        async with self._connection_factory() as connection:
            cursor = await connection.execute(_DELETE_SQL, (workspace_id, source_id))
            deleted = await cursor.fetchone()
        if deleted is None:
            raise LookupError("CSV Data Source was not found in this workspace")

    def _record_from_row(self, row: tuple[object, ...]) -> CsvSourceRecord:
        if len(row) != 2:
            raise RuntimeError("PostgreSQL CSV source repository returned an invalid row")
        payload, version = row
        if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
            raise RuntimeError("PostgreSQL CSV source repository returned an invalid version")
        return CsvSourceRecord(
            snapshot=decode_csv_source_snapshot(
                payload,
                path_resolver=self._path_resolver,
            ),
            version=version,
        )


def local_upload_path_resolver(file_store: CsvFileStore) -> UploadPathResolver:
    """Adapt a file store's keyword-only path resolver to the codec boundary."""

    def resolve(workspace_id: str, upload_id: str) -> Path:
        return file_store.path_for(workspace_id=workspace_id, upload_id=upload_id)

    return resolve


__all__ = [
    "AsyncCsvSourceConnection",
    "CsvSourceConnectionFactory",
    "PostgresCsvSourceRepository",
    "local_upload_path_resolver",
]
