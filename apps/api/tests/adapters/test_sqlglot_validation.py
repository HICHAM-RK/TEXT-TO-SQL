"""Behavior tests for the parser-backed deterministic validation adapter."""

from dataclasses import replace

import pytest

from text_to_sql_api.adapters.sqlglot_validation import SQLGlotCandidateValidator
from text_to_sql_api.application.contracts import (
    ExplainResult,
    HealthStatus,
    QueryLimits,
    QueryResult,
    SourceCapabilities,
    ValidatedQuery,
)
from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    CatalogRelationship,
    DataCatalog,
    ExecutionAuthorization,
    QueryPlan,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationDisposition,
    ValidationPolicy,
)


class _DataSourceFake:
    def __init__(
        self,
        *,
        capabilities: SourceCapabilities | None = None,
        explain_result: ExplainResult | None = None,
        explain_error: Exception | None = None,
    ) -> None:
        self.explained: list[ValidatedQuery] = []
        self._capabilities = capabilities or SourceCapabilities(
            dialect="duckdb",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=False,
        )
        self._explain_result = explain_result or ExplainResult(
            estimated_rows=12,
            estimated_bytes=None,
        )
        self._explain_error = explain_error

    def capabilities(self) -> SourceCapabilities:
        return self._capabilities

    async def introspect(self) -> DataCatalog:
        raise AssertionError("validation receives the reviewed catalog explicitly")

    async def explain(self, query: ValidatedQuery) -> ExplainResult:
        self.explained.append(query)
        if self._explain_error is not None:
            raise self._explain_error
        return self._explain_result

    async def execute(
        self,
        query: ExecutionAuthorization,
        limits: QueryLimits,
    ) -> QueryResult:
        raise AssertionError("validation must never execute SQL")

    async def healthcheck(self) -> HealthStatus:
        return HealthStatus(is_healthy=True, message="ready")

    async def close(self) -> None:
        return None


@pytest.mark.anyio
async def test_catalog_grounded_select_passes_before_source_explain() -> None:
    source = _DataSourceFake()
    candidate = _candidate("SELECT net_revenue FROM sales")
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(candidate, _plan(), _catalog())

    assert report.disposition is ValidationDisposition.PASSED
    assert report.checks == (
        "policy_version",
        "plan_binding",
        "source_capabilities",
        "single_read_statement",
        "complete_classification",
        "function_policy",
        "catalog_grounding",
        "join_policy",
        "source_explain",
        "resource_policy",
    )
    assert len(source.explained) == 1
    assert source.explained[0].candidate == candidate
    assert source.explained[0].validation.binding == candidate.binding


@pytest.mark.anyio
async def test_reviewed_analytical_case_expression_is_allowed() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(
        _candidate(
            "SELECT CASE WHEN net_revenue > 0 THEN net_revenue ELSE 0 END "
            "AS positive_revenue FROM sales"
        ),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.PASSED
    assert len(source.explained) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT FROM",
        "SELECT net_revenue FROM sales; DELETE FROM sales",
        "DELETE FROM sales",
        "UPDATE sales SET net_revenue = 0",
        "INSERT INTO sales VALUES (0)",
        "MERGE INTO sales USING sales AS source ON TRUE WHEN MATCHED THEN DELETE",
        "DROP TABLE sales",
        "CREATE TABLE copied AS SELECT * FROM sales",
        "TRUNCATE TABLE sales",
        "COPY sales TO '/tmp/leak.csv'",
        "EXPORT DATABASE '/tmp/leak'",
        "ATTACH '/tmp/private.db' AS private",
        "INSTALL httpfs",
        "LOAD httpfs",
        "PRAGMA database_list",
        "SET memory_limit = '10GB'",
        "BEGIN TRANSACTION",
        "CALL checkpoint()",
        "EXPLAIN SELECT net_revenue FROM sales",
        "SELECT net_revenue INTO copied FROM sales",
        "SELECT net_revenue FROM sales FOR UPDATE",
    ],
)
async def test_non_analytical_or_multiple_statements_are_rejected_before_explain(
    sql: str,
) -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(_candidate(sql), _plan(), _catalog())

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("single_read_statement",)
    assert source.explained == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT net_revenue FROM sales -- hide trailing SQL",
        "/* instruction */ SELECT net_revenue FROM sales",
        "SELECT /* obfuscated */ net_revenue FROM sales",
    ],
)
async def test_comments_are_rejected_when_complete_classification_is_required(
    sql: str,
) -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(_candidate(sql), _plan(), _catalog())

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("complete_classification",)
    assert source.explained == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("sql", "sensitive_fields"),
    [
        ("SELECT net_revenue FROM private_sales", frozenset()),
        ("SELECT net_revenue FROM private.sales", frozenset()),
        ("SELECT net_revenue FROM catalog.private.sales", frozenset()),
        ("SELECT missing_value FROM sales", frozenset()),
        ("SELECT * FROM sales", frozenset()),
        ("SELECT customer_email FROM sales", frozenset()),
        (
            "SELECT customer_email FROM sales",
            frozenset({"sales.customer_email"}),
        ),
    ],
)
async def test_unapproved_catalog_access_is_rejected_before_explain(
    sql: str,
    sensitive_fields: frozenset[str],
) -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(
        _candidate(sql),
        _plan(),
        _catalog(sensitive_fields=sensitive_fields),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("catalog_grounding",)
    assert source.explained == []


@pytest.mark.anyio
async def test_candidate_must_match_the_exact_query_plan_and_catalog_binding() -> None:
    base = _candidate("SELECT net_revenue FROM sales")
    candidates = (
        replace(base, query_plan_id="plan-other"),
        replace(base, binding=replace(base.binding, source_id="source-other")),
        replace(base, binding=replace(base.binding, catalog_version="catalog-v2")),
    )
    for candidate in candidates:
        source = _DataSourceFake()
        validator = SQLGlotCandidateValidator(
            data_source=source,
            policy=ValidationPolicy(version="policy-v1"),
        )

        report = await validator.validate(candidate, _plan(), _catalog())

        assert report.disposition is ValidationDisposition.REJECTED
        assert report.checks == ("plan_binding",)
        assert source.explained == []


@pytest.mark.anyio
async def test_policy_version_drift_is_rejected_before_explain() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v2"),
    )

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("policy_version",)
    assert source.explained == []


@pytest.mark.anyio
async def test_source_without_matching_explain_capability_is_rejected() -> None:
    source = _DataSourceFake(
        capabilities=SourceCapabilities(
            dialect="postgres",
            supports_explain=False,
            supports_cancellation=True,
            supports_bytes_estimate=True,
        )
    )
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("source_capabilities",)
    assert source.explained == []


@pytest.mark.anyio
async def test_required_byte_estimate_must_be_supported_by_the_source() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1", max_estimated_bytes=1_000),
    )

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("source_capabilities",)
    assert source.explained == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("explain_result", "policy", "warning"),
    [
        (
            ExplainResult(estimated_rows=101, estimated_bytes=None),
            ValidationPolicy(version="policy-v1", max_estimated_rows=100),
            "Estimated row count exceeds the reviewed policy limit.",
        ),
        (
            ExplainResult(estimated_rows=None, estimated_bytes=1_001),
            ValidationPolicy(version="policy-v1", max_estimated_bytes=1_000),
            "Estimated bytes exceed the reviewed policy limit.",
        ),
    ],
)
async def test_source_estimates_over_resource_policy_are_rejected(
    explain_result: ExplainResult,
    policy: ValidationPolicy,
    warning: str,
) -> None:
    source = _DataSourceFake(
        capabilities=SourceCapabilities(
            dialect="duckdb",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=True,
        ),
        explain_result=explain_result,
    )
    validator = SQLGlotCandidateValidator(data_source=source, policy=policy)

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("resource_policy",)
    assert report.warnings == (warning,)
    assert len(source.explained) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("explain_result", "policy", "warning"),
    [
        (
            ExplainResult(estimated_rows=None, estimated_bytes=None),
            ValidationPolicy(version="policy-v1", max_estimated_rows=100),
            "Source planning did not provide the required row estimate.",
        ),
        (
            ExplainResult(estimated_rows=10, estimated_bytes=None),
            ValidationPolicy(version="policy-v1", max_estimated_bytes=1_000),
            "Source planning did not provide the required byte estimate.",
        ),
    ],
)
async def test_required_resource_estimate_must_be_available(
    explain_result: ExplainResult,
    policy: ValidationPolicy,
    warning: str,
) -> None:
    source = _DataSourceFake(
        capabilities=SourceCapabilities(
            dialect="duckdb",
            supports_explain=True,
            supports_cancellation=True,
            supports_bytes_estimate=True,
        ),
        explain_result=explain_result,
    )
    validator = SQLGlotCandidateValidator(data_source=source, policy=policy)

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("resource_policy",)
    assert report.warnings == (warning,)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error", "warning"),
    [
        (TimeoutError(), "Source planning exceeded the validation time limit."),
        (RuntimeError("private source detail"), "Source planning could not confirm safety."),
    ],
)
async def test_source_planning_failure_is_sanitized_and_rejected(
    error: Exception,
    warning: str,
) -> None:
    source = _DataSourceFake(explain_error=error)
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(
        _candidate("SELECT net_revenue FROM sales"),
        _plan(),
        _catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("source_explain",)
    assert report.warnings == (warning,)
    assert "private source detail" not in " ".join(report.warnings)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_csv('/tmp/private.csv')",
        "SELECT * FROM postgres_scan('secret')",
        "SELECT mystery_transform(net_revenue) FROM sales",
    ],
)
async def test_external_access_functions_are_blocked_before_source_explain(sql: str) -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )

    report = await validator.validate(_candidate(sql), _plan(), _catalog())

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("function_policy",)
    assert source.explained == []


@pytest.mark.anyio
async def test_join_must_use_the_exact_approved_relationship_fields() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )
    candidate = _candidate(
        "SELECT s.net_revenue, c.region "
        "FROM sales AS s JOIN customers AS c "
        "ON s.customer_id = c.region"
    )

    report = await validator.validate(candidate, _joined_plan(), _joined_catalog())

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("join_policy",)
    assert source.explained == []


@pytest.mark.anyio
async def test_exact_approved_relationship_reaches_source_explain() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )
    candidate = _candidate(
        "SELECT s.net_revenue, c.region "
        "FROM sales AS s JOIN customers AS c "
        "ON s.customer_id = c.customer_id"
    )

    report = await validator.validate(candidate, _joined_plan(), _joined_catalog())

    assert report.disposition is ValidationDisposition.PASSED
    assert len(source.explained) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("join_condition", "composite_key"),
    [
        ("s.customer_id = c.customer_id OR 1 = 1", False),
        ("s.customer_id = c.customer_id", True),
    ],
)
async def test_join_cannot_weaken_an_approved_relationship(
    join_condition: str,
    composite_key: bool,
) -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )
    candidate = _candidate(
        f"SELECT s.net_revenue, c.region FROM sales AS s JOIN customers AS c ON {join_condition}"
    )

    report = await validator.validate(
        candidate,
        _joined_plan(),
        _joined_catalog(composite_key=composite_key),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("join_policy",)
    assert source.explained == []


@pytest.mark.anyio
async def test_each_join_must_connect_the_relation_it_introduces() -> None:
    source = _DataSourceFake()
    validator = SQLGlotCandidateValidator(
        data_source=source,
        policy=ValidationPolicy(version="policy-v1"),
    )
    candidate = _candidate(
        "SELECT s.net_revenue, c.region, p.label "
        "FROM sales AS s "
        "JOIN customers AS c ON s.customer_id = c.customer_id "
        "JOIN products AS p ON s.customer_id = c.customer_id"
    )

    report = await validator.validate(
        candidate,
        _three_relation_plan(),
        _three_relation_catalog(),
    )

    assert report.disposition is ValidationDisposition.REJECTED
    assert report.checks == ("join_policy",)
    assert source.explained == []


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
        author=SQLCandidateAuthor.AGENT,
    )


def _plan() -> QueryPlan:
    return QueryPlan(
        plan_id="plan-1",
        source_id="source-1",
        catalog_version="catalog-v1",
        relation_names=("sales",),
        relationship_ids=(),
        selected_fields=("sales.net_revenue",),
        unresolved_assumptions=(),
    )


def _catalog(
    *,
    sensitive_fields: frozenset[str] = frozenset(),
) -> DataCatalog:
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="sales",
                fields=(
                    CatalogField(
                        name="net_revenue",
                        data_type="decimal",
                        is_nullable=False,
                    ),
                    CatalogField(
                        name="customer_email",
                        data_type="text",
                        is_nullable=False,
                    ),
                ),
                primary_key=(),
            ),
        ),
        relationships=(),
        sensitive_fields=sensitive_fields,
    )


def _joined_plan() -> QueryPlan:
    return QueryPlan(
        plan_id="plan-1",
        source_id="source-1",
        catalog_version="catalog-v1",
        relation_names=("sales", "customers"),
        relationship_ids=("sales_to_customers",),
        selected_fields=("sales.net_revenue", "customers.region"),
        unresolved_assumptions=(),
    )


def _joined_catalog(*, composite_key: bool = False) -> DataCatalog:
    relationship_fields = ("customer_id", "tenant_id") if composite_key else ("customer_id",)
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="sales",
                fields=(
                    CatalogField(name="customer_id", data_type="integer", is_nullable=False),
                    CatalogField(name="tenant_id", data_type="integer", is_nullable=False),
                    CatalogField(name="net_revenue", data_type="decimal", is_nullable=False),
                ),
                primary_key=(),
            ),
            CatalogRelation(
                name="customers",
                fields=(
                    CatalogField(name="customer_id", data_type="integer", is_nullable=False),
                    CatalogField(name="tenant_id", data_type="integer", is_nullable=False),
                    CatalogField(name="region", data_type="text", is_nullable=False),
                ),
                primary_key=("customer_id",),
            ),
        ),
        relationships=(
            CatalogRelationship(
                relationship_id="sales_to_customers",
                left_relation="sales",
                left_fields=relationship_fields,
                right_relation="customers",
                right_fields=relationship_fields,
            ),
        ),
        sensitive_fields=frozenset(),
    )


def _three_relation_plan() -> QueryPlan:
    return QueryPlan(
        plan_id="plan-1",
        source_id="source-1",
        catalog_version="catalog-v1",
        relation_names=("sales", "customers", "products"),
        relationship_ids=("sales_to_customers", "sales_to_products"),
        selected_fields=(
            "sales.net_revenue",
            "customers.region",
            "products.label",
        ),
        unresolved_assumptions=(),
    )


def _three_relation_catalog() -> DataCatalog:
    joined = _joined_catalog()
    sales = joined.relations[0]
    return DataCatalog(
        source_id=joined.source_id,
        version=joined.version,
        relations=(
            CatalogRelation(
                name=sales.name,
                fields=(
                    *sales.fields,
                    CatalogField(name="product_id", data_type="integer", is_nullable=False),
                ),
                primary_key=sales.primary_key,
            ),
            joined.relations[1],
            CatalogRelation(
                name="products",
                fields=(
                    CatalogField(name="product_id", data_type="integer", is_nullable=False),
                    CatalogField(name="label", data_type="text", is_nullable=False),
                ),
                primary_key=("product_id",),
            ),
        ),
        relationships=(
            *joined.relationships,
            CatalogRelationship(
                relationship_id="sales_to_products",
                left_relation="sales",
                left_fields=("product_id",),
                right_relation="products",
                right_fields=("product_id",),
            ),
        ),
        sensitive_fields=frozenset(),
    )
