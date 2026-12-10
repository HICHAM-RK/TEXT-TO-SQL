"""Contract tests for the local CSV/DuckDB Data Source adapter."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.application.contracts import QueryLimits, ValidatedQuery
from text_to_sql_api.domain import (
    Approval,
    ApprovalStatus,
    ExecutionAuthorization,
    ExecutionContext,
    SourceStatus,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
    authorize_execution,
)


@pytest.mark.anyio
async def test_csv_adapter_introspects_explains_and_executes_a_bounded_query(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text(
        "region,net_revenue\nNorth,1250.00\nSouth,980.50\nNorth,1430.25\nWest,760.00\n",
        encoding="utf-8",
    )
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": csv_path},
        sensitive_fields=frozenset(),
    )

    try:
        catalog = await adapter.introspect()
        assert catalog.source_id == "source-1"
        assert catalog.version == "catalog-v1"
        assert catalog.relation_names == frozenset({"sales"})
        assert tuple(field.name for field in catalog.relations[0].fields) == (
            "region",
            "net_revenue",
        )

        health = await adapter.healthcheck()
        assert health.is_healthy is True

        candidate = _candidate(
            "SELECT region, SUM(net_revenue) AS total FROM sales GROUP BY region ORDER BY region"
        )
        validation = ValidationReport.passed_for(candidate, checks=("read_only",))
        explain = await adapter.explain(ValidatedQuery(candidate, validation))
        assert explain.warnings == ()

        approval = Approval.grant(
            approval_id="approval-1",
            candidate=candidate,
            validation=validation,
            granted_at=datetime(2026, 11, 24, tzinfo=UTC),
        )
        authorization = authorize_execution(
            context=ExecutionContext(
                source_id="source-1",
                source_status=SourceStatus.ACTIVE,
                catalog_version="catalog-v1",
                semantic_version="semantic-v1",
                policy_version="policy-v1",
            ),
            candidate=candidate,
            validation=validation,
            approval=approval,
            attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
        )
        result = await adapter.execute(
            authorization,
            QueryLimits(timeout_seconds=2, max_rows=2),
        )

        assert result.columns == ("region", "total")
        assert tuple(row[0] for row in result.rows) == ("North", "South")
        totals = tuple(row[1] for row in result.rows)
        assert all(isinstance(total, (int, float)) for total in totals)
        assert totals == pytest.approx((2680.25, 980.5))
        assert result.is_truncated is True

        complete_result = await adapter.execute(
            _authorization(candidate),
            QueryLimits(timeout_seconds=2, max_rows=3),
        )
        assert len(complete_result.rows) == 3
        assert complete_result.is_truncated is False
    finally:
        await adapter.close()


@pytest.mark.anyio
async def test_csv_adapter_reports_missing_files_without_leaking_paths(
    tmp_path: Path,
) -> None:
    missing_path = tmp_path / "private" / "missing.csv"
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": missing_path},
        sensitive_fields=frozenset(),
    )

    try:
        health = await adapter.healthcheck()
        assert health.is_healthy is False
        assert health.message == "CSV source is unavailable"
        assert str(missing_path) not in health.message
    finally:
        await adapter.close()


@pytest.mark.anyio
async def test_csv_adapter_requires_exact_validation_and_consumed_approval(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("value\n1\n", encoding="utf-8")
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": csv_path},
        sensitive_fields=frozenset(),
    )
    candidate = _candidate("SELECT value FROM sales")
    rejected = ValidationReport.rejected_for(candidate, checks=("read_only",))
    granted = Approval(
        approval_id="approval-1",
        binding=candidate.binding,
        status=ApprovalStatus.GRANTED,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )

    try:
        with pytest.raises(ValueError, match="passed SQL Candidate"):
            await adapter.explain(ValidatedQuery(candidate, rejected))
        with pytest.raises(ValueError, match="consumed Approval"):
            await adapter.execute(
                ExecutionAuthorization(candidate=candidate, approval=granted),
                QueryLimits(timeout_seconds=1, max_rows=10),
            )
    finally:
        await adapter.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "limits, message",
    [
        (QueryLimits(timeout_seconds=0, max_rows=10), "timeout"),
        (QueryLimits(timeout_seconds=1, max_rows=0), "row limit"),
        (QueryLimits(timeout_seconds=1, max_rows=10, max_bytes=0), "byte limit"),
    ],
)
async def test_csv_adapter_rejects_non_positive_limits(
    tmp_path: Path,
    limits: QueryLimits,
    message: str,
) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("value\n1\n", encoding="utf-8")
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": csv_path},
        sensitive_fields=frozenset(),
    )

    try:
        with pytest.raises(ValueError, match=message):
            await adapter.execute(_authorization(_candidate("SELECT value FROM sales")), limits)
    finally:
        await adapter.close()


@pytest.mark.anyio
async def test_csv_adapter_enforces_timeout_and_close_lifecycle(tmp_path: Path) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("value\n1\n", encoding="utf-8")
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": csv_path},
        sensitive_fields=frozenset(),
    )

    with pytest.raises(TimeoutError, match="exceeded"):
        await adapter.execute(
            _authorization(_candidate("SELECT value FROM sales")),
            QueryLimits(timeout_seconds=1e-9, max_rows=10),
        )

    await adapter.close()
    await adapter.close()
    with pytest.raises(RuntimeError, match="closed"):
        await adapter.introspect()


def test_csv_adapter_rejects_untrusted_table_names(tmp_path: Path) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("value\n1\n", encoding="utf-8")

    with pytest.raises(ValueError, match="table name"):
        CsvDuckDBAdapter(
            source_id="source-1",
            catalog_version="catalog-v1",
            tables={"sales; DROP TABLE sales": csv_path},
            sensitive_fields=frozenset(),
        )


@pytest.mark.parametrize(
    "source_id, catalog_version, tables, message",
    [
        ("", "catalog-v1", {"sales": Path("sales.csv")}, "source_id"),
        ("source-1", "", {"sales": Path("sales.csv")}, "catalog_version"),
        ("source-1", "catalog-v1", {}, "at least one"),
    ],
)
def test_csv_adapter_rejects_incomplete_configuration(
    source_id: str,
    catalog_version: str,
    tables: dict[str, Path],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        CsvDuckDBAdapter(
            source_id=source_id,
            catalog_version=catalog_version,
            tables=tables,
            sensitive_fields=frozenset(),
        )


def _candidate(sql: str) -> SQLCandidate:
    return SQLCandidate.create(
        candidate_id="candidate-1",
        sql=sql,
        dialect="duckdb",
        source_id="source-1",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        evidence_bundle_id="evidence-1",
        query_plan_id="plan-1",
        author=SQLCandidateAuthor.USER,
    )


def _authorization(candidate: SQLCandidate) -> ExecutionAuthorization:
    validation = ValidationReport.passed_for(candidate, checks=("read_only",))
    approval = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=validation,
        granted_at=datetime(2026, 11, 24, tzinfo=UTC),
    )
    return authorize_execution(
        context=ExecutionContext(
            source_id="source-1",
            source_status=SourceStatus.ACTIVE,
            catalog_version="catalog-v1",
            semantic_version="semantic-v1",
            policy_version="policy-v1",
        ),
        candidate=candidate,
        validation=validation,
        approval=approval,
        attempted_at=datetime(2026, 11, 24, 12, tzinfo=UTC),
    )


@pytest.mark.anyio
async def test_csv_preserves_ambiguous_dates_currency_and_identifiers(tmp_path: Path) -> None:
    csv_path = tmp_path / "entries.csv"
    csv_path.write_text(
        'day,code,price,notes\n01/02/2026,001,"€1,200","one\ntwo"\n03/04/2026,002,$19,\n',
        encoding="utf-8",
    )
    adapter = CsvDuckDBAdapter(
        source_id="source-1",
        catalog_version="catalog-v1",
        tables={"sales": csv_path},
        sensitive_fields=frozenset(),
    )
    try:
        catalog = await adapter.introspect()
        assert all(field.data_type == "VARCHAR" for field in catalog.relations[0].fields)
        result = await adapter.execute(
            _authorization(_candidate("SELECT day, code, price, notes FROM sales ORDER BY code")),
            QueryLimits(timeout_seconds=2, max_rows=3),
        )
        assert result.rows == (
            ("01/02/2026", "001", "€1,200", "one\ntwo"),
            ("03/04/2026", "002", "$19", None),
        )
    finally:
        await adapter.close()
