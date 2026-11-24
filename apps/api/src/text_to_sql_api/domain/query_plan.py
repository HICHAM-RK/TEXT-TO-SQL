"""Catalog-grounded Query Plan values and validation."""

from __future__ import annotations

from dataclasses import dataclass

from text_to_sql_api.domain.errors import (
    CatalogMismatchError,
    SensitiveFieldError,
    UnapprovedRelationshipError,
    UnresolvedAssumptionError,
)


@dataclass(frozen=True, slots=True)
class CatalogField:
    """Typed field discovered in one catalog relation."""

    name: str
    data_type: str
    is_nullable: bool


@dataclass(frozen=True, slots=True)
class CatalogRelation:
    """Queryable relation with fields and an optional primary key."""

    name: str
    fields: tuple[CatalogField, ...]
    primary_key: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CatalogRelationship:
    """Approved field mapping between two catalog relations."""

    relationship_id: str
    left_relation: str
    left_fields: tuple[str, ...]
    right_relation: str
    right_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DataCatalog:
    """Immutable structural facts approved for one Data Source version."""

    source_id: str
    version: str
    relations: tuple[CatalogRelation, ...]
    relationships: tuple[CatalogRelationship, ...]
    sensitive_fields: frozenset[str]

    @property
    def relation_names(self) -> frozenset[str]:
        return frozenset(relation.name for relation in self.relations)

    @property
    def relationship_ids(self) -> frozenset[str]:
        return frozenset(relationship.relationship_id for relationship in self.relationships)


@dataclass(frozen=True, slots=True)
class QueryPlan:
    """Displayable business interpretation and selected data path."""

    plan_id: str
    source_id: str
    catalog_version: str
    relation_names: tuple[str, ...]
    relationship_ids: tuple[str, ...]
    selected_fields: tuple[str, ...]
    unresolved_assumptions: tuple[str, ...]


def validate_query_plan(
    plan: QueryPlan,
    catalog: DataCatalog,
    *,
    allowed_sensitive_fields: frozenset[str] = frozenset(),
) -> QueryPlan:
    """Return a grounded plan or raise the first deterministic rule failure."""

    if plan.source_id != catalog.source_id or plan.catalog_version != catalog.version:
        raise CatalogMismatchError("Query Plan does not match its Data Catalog version")

    unknown_relations = set(plan.relation_names).difference(catalog.relation_names)
    if unknown_relations:
        names = ", ".join(sorted(unknown_relations))
        raise CatalogMismatchError(f"Unknown relations in Query Plan: {names}")

    unapproved_relationships = set(plan.relationship_ids).difference(catalog.relationship_ids)
    if unapproved_relationships:
        names = ", ".join(sorted(unapproved_relationships))
        raise UnapprovedRelationshipError(f"Unapproved relationships: {names}")

    disallowed_sensitive_fields = (
        set(plan.selected_fields)
        .intersection(catalog.sensitive_fields)
        .difference(allowed_sensitive_fields)
    )
    if disallowed_sensitive_fields:
        names = ", ".join(sorted(disallowed_sensitive_fields))
        raise SensitiveFieldError(f"Sensitive fields require explicit permission: {names}")

    if plan.unresolved_assumptions:
        assumptions = "; ".join(plan.unresolved_assumptions)
        raise UnresolvedAssumptionError(f"Query Plan requires clarification: {assumptions}")

    return plan
