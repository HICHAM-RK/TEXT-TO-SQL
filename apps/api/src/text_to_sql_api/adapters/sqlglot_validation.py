"""SQLGlot-backed deterministic SQL validation."""

from dataclasses import dataclass

from sqlglot import exp, parse
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify

from text_to_sql_api.application.contracts import ValidatedQuery
from text_to_sql_api.application.ports import DataSource
from text_to_sql_api.domain import (
    DataCatalog,
    QueryPlan,
    SQLCandidate,
    ValidationPolicy,
    ValidationReport,
    validate_query_plan,
)
from text_to_sql_api.domain.errors import DomainError

_PASSING_CHECKS = (
    "policy_version",
    "source_capabilities",
    "single_read_statement",
    "function_policy",
    "catalog_grounding",
    "join_policy",
    "source_explain",
    "resource_policy",
)


@dataclass(frozen=True, slots=True)
class SQLGlotCandidateValidator:
    """Fail-closed validator for one source and reviewed policy version."""

    data_source: DataSource
    policy: ValidationPolicy

    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport:
        """Validate deterministic rules before requesting a non-executing source plan."""

        failure = self._deterministic_failure(candidate, plan, catalog)
        if failure is not None:
            return ValidationReport.rejected_for(candidate, checks=(failure,))

        provisional = ValidationReport.passed_for(
            candidate,
            checks=_PASSING_CHECKS[:-2],
        )
        explained = await self.data_source.explain(
            ValidatedQuery(candidate=candidate, validation=provisional)
        )

        if (
            self.policy.max_estimated_rows is not None
            and explained.estimated_rows is not None
            and explained.estimated_rows > self.policy.max_estimated_rows
        ):
            return ValidationReport.rejected_for(
                candidate,
                checks=("resource_policy",),
                warnings=("Estimated row count exceeds the reviewed policy limit.",),
            )
        if (
            self.policy.max_estimated_bytes is not None
            and explained.estimated_bytes is not None
            and explained.estimated_bytes > self.policy.max_estimated_bytes
        ):
            return ValidationReport.rejected_for(
                candidate,
                checks=("resource_policy",),
                warnings=("Estimated bytes exceed the reviewed policy limit.",),
            )

        return ValidationReport.passed_for(
            candidate,
            checks=_PASSING_CHECKS,
            warnings=explained.warnings,
        )

    def _deterministic_failure(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> str | None:
        if candidate.binding.policy_version != self.policy.version:
            return "policy_version"

        capabilities = self.data_source.capabilities()
        if not capabilities.supports_explain or candidate.dialect != capabilities.dialect:
            return "source_capabilities"

        try:
            statements = parse(candidate.sql, read=candidate.dialect)
        except (ParseError, ValueError):
            return "single_read_statement"
        if len(statements) != 1 or not isinstance(statements[0], exp.Query):
            return "single_read_statement"
        statement = statements[0]
        if statement.find(exp.Into) is not None or statement.find(exp.Lock) is not None:
            return "single_read_statement"
        if _uses_blocked_function(statement, self.policy.blocked_functions):
            return "function_policy"

        try:
            validate_query_plan(
                plan,
                catalog,
                allowed_sensitive_fields=self.policy.allowed_sensitive_fields,
            )
        except DomainError:
            return "catalog_grounding"

        referenced_relations = {
            table.name
            for table in statement.find_all(exp.Table)
            if table.name not in _cte_names(statement)
        }
        if referenced_relations != set(plan.relation_names):
            return "catalog_grounding"
        if _has_unbounded_star(statement):
            return "catalog_grounding"
        if not _columns_are_grounded(
            statement,
            catalog,
            dialect=candidate.dialect,
            allowed_sensitive_fields=self.policy.allowed_sensitive_fields,
        ):
            return "catalog_grounding"
        if not _joins_are_approved(statement, plan, catalog):
            return "join_policy"

        return None


def _cte_names(statement: exp.Query) -> frozenset[str]:
    return frozenset(cte.alias for cte in statement.find_all(exp.CTE))


def _uses_blocked_function(
    statement: exp.Query,
    blocked_functions: frozenset[str],
) -> bool:
    for function in statement.find_all(exp.Func):
        name = function.name if isinstance(function, exp.Anonymous) else function.sql_name()
        if name.lower() in blocked_functions:
            return True
    return False


def _has_unbounded_star(statement: exp.Query) -> bool:
    return any(
        isinstance(star.parent, (exp.Select, exp.Column)) for star in statement.find_all(exp.Star)
    )


def _columns_are_grounded(
    statement: exp.Query,
    catalog: DataCatalog,
    *,
    dialect: str,
    allowed_sensitive_fields: frozenset[str],
) -> bool:
    schema: dict[str, object] = {
        relation.name: {field.name: field.data_type for field in relation.fields}
        for relation in catalog.relations
    }
    try:
        qualified = qualify(
            statement.copy(),
            dialect=dialect,
            schema=schema,
            validate_qualify_columns=True,
            quote_identifiers=False,
        )
    except OptimizeError:
        return False

    cte_names = _cte_names(statement)
    catalog_relations = catalog.relation_names
    relation_by_alias = {
        table.alias_or_name: table.name
        for table in qualified.find_all(exp.Table)
        if table.name in catalog_relations and table.name not in cte_names
    }
    accessed_fields = {
        f"{relation_by_alias[column.table]}.{column.name}"
        for column in qualified.find_all(exp.Column)
        if column.table in relation_by_alias
    }
    return not (
        accessed_fields.intersection(catalog.sensitive_fields).difference(allowed_sensitive_fields)
    )


def _joins_are_approved(
    statement: exp.Query,
    plan: QueryPlan,
    catalog: DataCatalog,
) -> bool:
    joins = tuple(statement.find_all(exp.Join))
    if not joins:
        return len(plan.relation_names) <= 1

    cte_names = _cte_names(statement)
    relation_by_alias = {
        table.alias_or_name: table.name
        for table in statement.find_all(exp.Table)
        if table.name in catalog.relation_names and table.name not in cte_names
    }
    relationships_by_id = {
        relationship.relationship_id: relationship for relationship in catalog.relationships
    }
    approved_relationship_pairs: list[frozenset[frozenset[str]]] = []
    for relationship_id in plan.relationship_ids:
        relationship = relationships_by_id[relationship_id]
        if len(relationship.left_fields) != len(relationship.right_fields):
            return False
        approved_relationship_pairs.append(
            frozenset(
                frozenset(
                    {
                        f"{relationship.left_relation}.{left_field}",
                        f"{relationship.right_relation}.{right_field}",
                    }
                )
                for left_field, right_field in zip(
                    relationship.left_fields,
                    relationship.right_fields,
                    strict=True,
                )
            )
        )

    for join in joins:
        condition = join.args.get("on")
        if not isinstance(condition, exp.Expression):
            return False
        if condition.find(exp.Or) is not None:
            return False
        join_pairs = frozenset(
            frozenset(
                {
                    _qualified_column(equality.this, relation_by_alias),
                    _qualified_column(equality.expression, relation_by_alias),
                }
            )
            for equality in condition.find_all(exp.EQ)
            if isinstance(equality.this, exp.Column) and isinstance(equality.expression, exp.Column)
        )
        if not any(
            required_pairs.issubset(join_pairs) for required_pairs in approved_relationship_pairs
        ):
            return False
    return True


def _qualified_column(column: exp.Column, relation_by_alias: dict[str, str]) -> str:
    relation = relation_by_alias.get(column.table, column.table)
    return f"{relation}.{column.name}"


__all__ = ["SQLGlotCandidateValidator"]
