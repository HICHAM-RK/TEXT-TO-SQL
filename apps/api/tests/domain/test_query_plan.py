"""Behavior tests for catalog-grounded Query Plan rules."""

import pytest

from text_to_sql_api.domain import (
    CatalogField,
    CatalogMismatchError,
    CatalogRelation,
    CatalogRelationship,
    DataCatalog,
    QueryPlan,
    SensitiveFieldError,
    UnapprovedRelationshipError,
    UnresolvedAssumptionError,
    validate_query_plan,
)


def test_query_plan_rejects_a_relationship_missing_from_the_catalog() -> None:
    plan = _plan(relationship_ids=("orders_to_customers",))

    with pytest.raises(UnapprovedRelationshipError, match="orders_to_customers"):
        validate_query_plan(plan, _catalog(relationship_ids=frozenset()))


@pytest.mark.parametrize(
    "relationship_ids",
    [(), ("orders_to_customers",)],
)
def test_multi_relation_plan_requires_an_approved_path_connecting_its_relations(
    relationship_ids: tuple[str, ...],
) -> None:
    plan = QueryPlan(
        plan_id="plan-join",
        source_id="source-1",
        catalog_version="catalog-v1",
        relation_names=("sales", "customers"),
        relationship_ids=relationship_ids,
        selected_fields=("sales.net_revenue",),
        unresolved_assumptions=(),
    )

    with pytest.raises(UnapprovedRelationshipError, match="approved relationship path"):
        validate_query_plan(
            plan,
            _catalog(relationship_ids=frozenset({"orders_to_customers"})),
        )


def test_query_plan_rejects_a_selected_field_missing_from_the_catalog() -> None:
    plan = _plan(selected_fields=("sales.gross_revenue",))

    with pytest.raises(CatalogMismatchError, match="sales.gross_revenue"):
        validate_query_plan(plan, _catalog())


def test_query_plan_requires_explicit_sensitive_field_permission() -> None:
    plan = _plan(selected_fields=("sales.net_revenue",))

    with pytest.raises(SensitiveFieldError, match="sales.net_revenue"):
        validate_query_plan(plan, _catalog(sensitive_fields=frozenset({"sales.net_revenue"})))

    validated = validate_query_plan(
        plan,
        _catalog(sensitive_fields=frozenset({"sales.net_revenue"})),
        allowed_sensitive_fields=frozenset({"sales.net_revenue"}),
    )
    assert validated.plan_id == plan.plan_id


def test_query_plan_cannot_advance_with_a_material_unresolved_assumption() -> None:
    plan = _plan(unresolved_assumptions=("Revenue could mean gross or net",))

    with pytest.raises(UnresolvedAssumptionError, match="Revenue could mean gross or net"):
        validate_query_plan(plan, _catalog())


def _plan(
    *,
    relationship_ids: tuple[str, ...] = (),
    selected_fields: tuple[str, ...] = ("sales.net_revenue",),
    unresolved_assumptions: tuple[str, ...] = (),
) -> QueryPlan:
    return QueryPlan(
        plan_id="plan-1",
        source_id="source-1",
        catalog_version="catalog-v1",
        relation_names=("sales",),
        relationship_ids=relationship_ids,
        selected_fields=selected_fields,
        unresolved_assumptions=unresolved_assumptions,
    )


def _catalog(
    *,
    relationship_ids: frozenset[str] = frozenset(),
    sensitive_fields: frozenset[str] = frozenset(),
) -> DataCatalog:
    relations = (
        CatalogRelation(
            name="sales",
            fields=(CatalogField(name="net_revenue", data_type="decimal", is_nullable=False),),
            primary_key=(),
        ),
        CatalogRelation(name="customers", fields=(), primary_key=("customer_id",)),
        CatalogRelation(name="orders", fields=(), primary_key=("order_id",)),
    )
    relationships = tuple(
        CatalogRelationship(
            relationship_id=relationship_id,
            left_relation="orders",
            left_fields=("customer_id",),
            right_relation="customers",
            right_fields=("customer_id",),
        )
        for relationship_id in relationship_ids
    )
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=relations,
        relationships=relationships,
        sensitive_fields=sensitive_fields,
    )
