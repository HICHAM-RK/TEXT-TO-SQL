"""Local CSV adapter backed by an isolated in-memory DuckDB connection."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import TypeVar, cast

import duckdb

from text_to_sql_api.application.contracts import (
    ColumnProfile,
    ExplainResult,
    HealthStatus,
    QueryLimits,
    QueryResult,
    RelationshipEvidence,
    ScalarValue,
    SourceCapabilities,
    ValidatedQuery,
)
from text_to_sql_api.application.csv_format import csv_delimiter
from text_to_sql_api.domain import (
    ApprovalStatus,
    CatalogField,
    CatalogRelation,
    DataCatalog,
    ExecutionAuthorization,
    ValidationDisposition,
)

_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_Result = TypeVar("_Result")


class CsvDuckDBAdapter:
    """Expose one reviewed collection of CSV files through the DataSource port."""

    def __init__(
        self,
        *,
        source_id: str,
        catalog_version: str,
        tables: Mapping[str, Path],
        sensitive_fields: frozenset[str],
        memory_limit_mb: int = 256,
        legacy_inference: bool = False,
    ) -> None:
        if not source_id:
            raise ValueError("source_id must not be empty")
        if not catalog_version:
            raise ValueError("catalog_version must not be empty")
        if not tables:
            raise ValueError("at least one CSV table is required")

        normalized_tables: dict[str, Path] = {}
        for table_name, path in tables.items():
            if _SAFE_IDENTIFIER.fullmatch(table_name) is None:
                raise ValueError(f"Untrusted table name: {table_name!r}")
            normalized_tables[table_name] = Path(path)

        if memory_limit_mb < 1:
            raise ValueError("DuckDB memory limit must be positive")
        self._legacy_inference = legacy_inference
        self._memory_limit_mb = memory_limit_mb
        self._source_id = source_id
        self._catalog_version = catalog_version
        self._tables = normalized_tables
        self._sensitive_fields = sensitive_fields
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix=f"csv-duckdb-{source_id}",
        )
        self._connection: duckdb.DuckDBPyConnection | None = None
        self._closed = False

    def capabilities(self) -> SourceCapabilities:
        """Describe the planning and execution guarantees of this adapter."""

        return SourceCapabilities(
            dialect="duckdb",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=False,
        )

    async def introspect(self) -> DataCatalog:
        """Infer a typed catalog without copying CSV rows into application memory."""

        return await self._run(self._introspect)

    async def explain(self, query: ValidatedQuery) -> ExplainResult:
        """Build a physical plan for an exact, deterministically validated candidate."""

        self._assert_validated_query(query)
        return await self._run(lambda: self._explain(query))

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        """Execute one consumed approval with timeout and row limits outside its SQL."""

        self._assert_authorization(query)
        self._assert_limits(limits)
        operation = asyncio.get_running_loop().run_in_executor(
            self._executor,
            self._execute,
            query,
            limits,
        )
        try:
            return await asyncio.wait_for(
                asyncio.shield(operation),
                timeout=limits.timeout_seconds,
            )
        except asyncio.CancelledError:
            connection = self._connection
            if connection is not None:
                connection.interrupt()
            with suppress(duckdb.Error):
                await operation
            raise
        except TimeoutError:
            connection = self._connection
            if connection is not None:
                connection.interrupt()
            with suppress(duckdb.Error):
                await operation
            raise TimeoutError(f"CSV query exceeded {limits.timeout_seconds:g} seconds") from None

    async def profile_column(self, relation: str, field: str) -> ColumnProfile:
        """Compute counts over at most the first 50,000 rows, without returning cells."""
        if relation not in self._tables or f"{relation}.{field}" in self._sensitive_fields:
            raise ValueError("This field is unavailable for profiling")
        quoted = '"' + field.replace('"', '""') + '"'

        def measure() -> ColumnProfile:
            counts = (
                self._get_connection()
                .execute(
                    f"SELECT COUNT(*), COUNT(*) - COUNT(value), COUNT(DISTINCT value) "
                    f'FROM (SELECT {quoted} AS value FROM "{relation}" LIMIT 50000) AS sample'
                )
                .fetchone()
            )
            if counts is None:
                raise ValueError("Column counts unavailable")
            return ColumnProfile(*(int(value) for value in counts))

        try:
            return await self._run(measure)
        except duckdb.Error:
            raise ValueError("Column counts could not be computed within source limits") from None

    async def compare_columns(
        self, left: str, left_field: str, right: str, right_field: str
    ) -> RelationshipEvidence:
        """Measure overlap of distinct non-null keys without materializing a many-to-many join."""

        def grouped(table: str, field: str) -> str:
            if table not in self._tables or f"{table}.{field}" in self._sensitive_fields:
                raise ValueError("This field is unavailable for relationship profiling")
            quoted = '"' + field.replace('"', '""') + '"'
            return (
                f"SELECT key_value, COUNT(*) AS frequency FROM "
                f'(SELECT {quoted} AS key_value FROM "{table}" LIMIT 50000) AS sample '
                "WHERE key_value IS NOT NULL GROUP BY key_value"
            )

        sql = (
            f"WITH lhs AS ({grouped(left, left_field)}), rhs AS ({grouped(right, right_field)}) "
            "SELECT COALESCE(SUM(lhs.frequency), 0), COUNT(lhs.frequency), "
            "COALESCE(SUM(rhs.frequency), 0), COUNT(rhs.frequency), "
            "COUNT(*) FILTER (WHERE lhs.frequency IS NOT NULL AND rhs.frequency IS NOT NULL) "
            "FROM lhs FULL OUTER JOIN rhs USING (key_value)"
        )

        def measure() -> RelationshipEvidence:
            row = self._get_connection().execute(sql).fetchone()
            if row is None:
                raise ValueError("Relationship statistics unavailable")
            return RelationshipEvidence(*(int(value) for value in row))

        try:
            return await self._run(measure)
        except duckdb.Error:
            raise ValueError("Comparison exceeds source limits") from None

    async def healthcheck(self) -> HealthStatus:
        """Verify that the source can be opened without exposing local paths."""

        try:
            await self._run(self._healthcheck)
        except (duckdb.Error, OSError, ValueError):
            return HealthStatus(is_healthy=False, message="CSV source is unavailable")
        return HealthStatus(is_healthy=True, message="CSV source is available")

    async def close(self) -> None:
        """Close the connection and its single-worker execution lane."""

        if self._closed:
            return
        await self._run(self._close_connection)
        self._closed = True
        self._executor.shutdown(wait=True, cancel_futures=True)

    async def _run(self, operation: Callable[[], _Result]) -> _Result:
        if self._closed:
            raise RuntimeError("CSV adapter is closed")
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, operation)

    def _get_connection(self) -> duckdb.DuckDBPyConnection:
        if self._connection is None:
            connection = duckdb.connect(
                database=":memory:",
                config={
                    "memory_limit": f"{self._memory_limit_mb}MB",
                    "threads": 1,
                    "max_temp_directory_size": "0B",
                },
            )
            try:
                for table_name, csv_path in self._tables.items():
                    if not csv_path.is_file():
                        raise FileNotFoundError("A configured CSV file is unavailable")
                    if csv_path.suffix.casefold() != ".csv":
                        raise ValueError("CSV sources must use a .csv extension")
                    if self._legacy_inference:
                        connection.read_csv(str(csv_path), header=True).to_view(table_name)
                        continue
                    connection.read_csv(
                        str(csv_path),
                        header=True,
                        delimiter=csv_delimiter(csv_path),
                        date_format="%Y-%m-%d",
                        timestamp_format="%Y-%m-%d %H:%M:%S",
                        sample_size=-1,
                        ignore_errors=False,
                    ).to_view(table_name)
                # Restrict external reads to the files backing this source's views.
                connection.execute(
                    "SET allowed_paths = ?", [[str(p) for p in self._tables.values()]]
                )
                connection.execute("SET enable_external_access = false")
                connection.execute("SET lock_configuration = true")
            except duckdb.Error:
                connection.close()
                raise ValueError(
                    "CSV inspection failed. Check column formats or split large files and retry."
                ) from None
            except Exception:
                connection.close()
                raise
            self._connection = connection
        return self._connection

    def _introspect(self) -> DataCatalog:
        connection = self._get_connection()
        relations: list[CatalogRelation] = []
        for table_name in sorted(self._tables):
            rows = connection.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = ?
                ORDER BY ordinal_position
                """,
                [table_name],
            ).fetchall()
            fields = tuple(
                CatalogField(
                    name=cast(str, row[0]),
                    data_type=cast(str, row[1]),
                    is_nullable=cast(str, row[2]) == "YES",
                )
                for row in rows
            )
            relations.append(CatalogRelation(name=table_name, fields=fields, primary_key=()))
        return DataCatalog(
            source_id=self._source_id,
            version=self._catalog_version,
            relations=tuple(relations),
            relationships=(),
            sensitive_fields=self._sensitive_fields,
        )

    def _explain(self, query: ValidatedQuery) -> ExplainResult:
        connection = self._get_connection()
        statements = connection.extract_statements(query.candidate.sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Expected one read-only statement")
        connection.sql(query.candidate.sql).explain()
        return ExplainResult(
            estimated_rows=None,
            estimated_bytes=None,
            warnings=query.validation.warnings,
        )

    def _execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        connection = self._get_connection()
        sql = query.candidate.sql.strip()
        if sql.endswith(";"):
            sql = sql[:-1]
        bounded_sql = f"SELECT * FROM ({sql}) AS __approved_query LIMIT {limits.max_rows + 1:d}"
        cursor = connection.execute(bounded_sql)
        columns = tuple(item[0] for item in cursor.description)
        fetched_rows = cursor.fetchall()
        is_truncated = len(fetched_rows) > limits.max_rows
        rows = tuple(
            tuple(self._normalize_scalar(value) for value in row)
            for row in fetched_rows[: limits.max_rows]
        )
        return QueryResult(columns=columns, rows=rows, is_truncated=is_truncated)

    def _healthcheck(self) -> None:
        self._get_connection().execute("SELECT 1").fetchone()

    def _close_connection(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _assert_validated_query(self, query: ValidatedQuery) -> None:
        if query.validation.binding != query.candidate.binding:
            raise ValueError("Validation Report does not match SQL Candidate")
        if query.validation.disposition is not ValidationDisposition.PASSED:
            raise ValueError("Only a passed SQL Candidate can be explained")
        if query.candidate.binding.source_id != self._source_id:
            raise ValueError("SQL Candidate belongs to a different Data Source")
        if query.candidate.binding.catalog_version != self._catalog_version:
            raise ValueError("SQL Candidate uses a different catalog version")
        if query.candidate.dialect != "duckdb":
            raise ValueError("SQL Candidate uses an unsupported dialect")

    def _assert_authorization(self, query: ExecutionAuthorization) -> None:
        if query.approval.status is not ApprovalStatus.CONSUMED:
            raise ValueError("Execution requires a consumed Approval")
        if query.approval.binding != query.candidate.binding:
            raise ValueError("Approval does not match SQL Candidate")
        if query.candidate.binding.source_id != self._source_id:
            raise ValueError("SQL Candidate belongs to a different Data Source")
        if query.candidate.binding.catalog_version != self._catalog_version:
            raise ValueError("SQL Candidate uses a different catalog version")
        if query.candidate.dialect != "duckdb":
            raise ValueError("SQL Candidate uses an unsupported dialect")

    @staticmethod
    def _assert_limits(limits: QueryLimits) -> None:
        if limits.timeout_seconds <= 0:
            raise ValueError("Query timeout must be positive")
        if limits.max_rows <= 0:
            raise ValueError("Query row limit must be positive")
        if limits.max_bytes is not None and limits.max_bytes <= 0:
            raise ValueError("Query byte limit must be positive")

    @staticmethod
    def _normalize_scalar(value: object) -> ScalarValue:
        if value is None or isinstance(
            value,
            (str, int, float, bool, date, datetime, Decimal),
        ):
            return value
        return str(value)


__all__ = ["CsvDuckDBAdapter"]
