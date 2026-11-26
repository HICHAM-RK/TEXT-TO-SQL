"""Strict loading and catalog grounding for reviewed semantic YAML packages."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from text_to_sql_api.domain import (
    DataCatalog,
    SemanticDefinitionSet,
    SemanticDefinitionStatus,
)

CanonicalName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
ArtifactIdentifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]
QualifiedField = Annotated[
    str,
    Field(pattern=r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$"),
]
NonEmptyText = Annotated[str, Field(min_length=1)]


class SemanticPackageError(ValueError):
    """A semantic package is malformed or does not match its bound catalog."""


class _StrictSemanticModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class SemanticManifest(_StrictSemanticModel):
    """Identity and review state for one immutable semantic version."""

    definition_set_id: ArtifactIdentifier
    workspace_id: ArtifactIdentifier
    version: ArtifactIdentifier
    catalog_version: ArtifactIdentifier
    status: SemanticDefinitionStatus
    approved_at: datetime | None = None

    @model_validator(mode="after")
    def validate_review_timestamp(self) -> SemanticManifest:
        if self.status is SemanticDefinitionStatus.APPROVED and self.approved_at is None:
            raise ValueError("An approved semantic package requires approved_at")
        if self.status is not SemanticDefinitionStatus.APPROVED and self.approved_at is not None:
            raise ValueError("Only an approved semantic package may set approved_at")
        return self


class EntityDefinition(_StrictSemanticModel):
    """Business entity mapped to one catalog relation and identifier."""

    kind: Literal["entity"]
    name: CanonicalName
    description: NonEmptyText
    relation: CanonicalName
    identifier: CanonicalName
    synonyms: tuple[NonEmptyText, ...] = ()


class DimensionDefinition(_StrictSemanticModel):
    """Queryable business dimension mapped to one catalog field."""

    kind: Literal["dimension"]
    name: CanonicalName
    description: NonEmptyText
    entity: CanonicalName
    field: QualifiedField
    synonyms: tuple[NonEmptyText, ...] = ()


class MetricAggregation(StrEnum):
    """Supported structured metric aggregations for semantic planning."""

    SUM = "sum"
    COUNT = "count"
    COUNT_DISTINCT = "count_distinct"
    AVERAGE = "average"
    MINIMUM = "minimum"
    MAXIMUM = "maximum"


class MetricFilter(_StrictSemanticModel):
    """Structured metric filter; it is data, never executable SQL."""

    field: QualifiedField
    operator: Literal["eq", "not_eq", "in", "not_in", "is_null", "is_not_null"]
    values: tuple[str | int | float | bool, ...] = ()

    @model_validator(mode="after")
    def validate_values(self) -> MetricFilter:
        value_free = {"is_null", "is_not_null"}
        if self.operator in value_free and self.values:
            raise ValueError(f"{self.operator} does not accept values")
        if self.operator not in value_free and not self.values:
            raise ValueError(f"{self.operator} requires at least one value")
        return self


class MetricDefinition(_StrictSemanticModel):
    """Business measurement expressed as a structured aggregation."""

    kind: Literal["metric"]
    name: CanonicalName
    description: NonEmptyText
    aggregation: MetricAggregation
    field: QualifiedField | None = None
    grain: tuple[CanonicalName, ...]
    filters: tuple[MetricFilter, ...] = ()
    synonyms: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_aggregation_field(self) -> MetricDefinition:
        if self.aggregation is MetricAggregation.COUNT:
            return self
        if self.field is None:
            raise ValueError(f"{self.aggregation} requires a field")
        return self


class RelationshipCardinality(StrEnum):
    """Reviewed cardinality of a semantic relationship."""

    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_ONE = "many_to_one"
    MANY_TO_MANY = "many_to_many"


class RelationshipDefinition(_StrictSemanticModel):
    """Business relationship bound to an approved catalog relationship."""

    kind: Literal["relationship"]
    name: CanonicalName
    description: NonEmptyText
    left_entity: CanonicalName
    right_entity: CanonicalName
    catalog_relationship_id: ArtifactIdentifier
    cardinality: RelationshipCardinality


class GlossaryTermDefinition(_StrictSemanticModel):
    """Reviewed business vocabulary and links to canonical semantic assets."""

    kind: Literal["glossary_term"]
    term: NonEmptyText
    definition: NonEmptyText
    synonyms: tuple[NonEmptyText, ...] = ()
    related_assets: tuple[CanonicalName, ...] = ()


@dataclass(frozen=True, slots=True)
class SemanticPackage:
    """One validated semantic version grounded in an immutable catalog."""

    definition_set: SemanticDefinitionSet
    catalog_version: str
    sensitive_fields: frozenset[str]
    entities: tuple[EntityDefinition, ...]
    dimensions: tuple[DimensionDefinition, ...]
    metrics: tuple[MetricDefinition, ...]
    relationships: tuple[RelationshipDefinition, ...]
    glossary_terms: tuple[GlossaryTermDefinition, ...]


def load_semantic_package(root: Path, *, catalog: DataCatalog) -> SemanticPackage:
    """Load strict reviewed YAML and reject any catalog-ungrounded meaning."""

    manifest = _load_model(root, Path("manifest.yaml"), SemanticManifest)
    entities = _load_directory(root, "entities", EntityDefinition)
    dimensions = _load_directory(root, "dimensions", DimensionDefinition)
    metrics = _load_directory(root, "metrics", MetricDefinition)
    relationships = _load_directory(root, "relationships", RelationshipDefinition)
    glossary_terms = _load_directory(root, "glossary", GlossaryTermDefinition)

    _validate_unique_names(entities, dimensions, metrics, relationships)
    _validate_catalog_grounding(
        manifest=manifest,
        catalog=catalog,
        entities=entities,
        dimensions=dimensions,
        metrics=metrics,
        relationships=relationships,
        glossary_terms=glossary_terms,
    )

    definition_set = SemanticDefinitionSet.create(
        definition_set_id=manifest.definition_set_id,
        workspace_id=manifest.workspace_id,
        version=manifest.version,
    )
    if manifest.status is SemanticDefinitionStatus.APPROVED:
        approved_at = manifest.approved_at
        if approved_at is None:
            raise SemanticPackageError("Approved semantic package is missing approved_at")
        definition_set = definition_set.approve(approved_at=approved_at)

    return SemanticPackage(
        definition_set=definition_set,
        catalog_version=manifest.catalog_version,
        sensitive_fields=catalog.sensitive_fields,
        entities=entities,
        dimensions=dimensions,
        metrics=metrics,
        relationships=relationships,
        glossary_terms=glossary_terms,
    )


def _load_directory[ModelT: _StrictSemanticModel](
    root: Path,
    directory: str,
    model: type[ModelT],
) -> tuple[ModelT, ...]:
    directory_path = root / directory
    if not directory_path.is_dir():
        raise SemanticPackageError(f"Missing semantic directory: {directory}")
    return tuple(
        _load_model(root, path.relative_to(root), model)
        for path in sorted(directory_path.glob("*.yaml"))
    )


def _load_model[ModelT: _StrictSemanticModel](
    root: Path,
    relative_path: Path,
    model: type[ModelT],
) -> ModelT:
    path = root / relative_path
    if path.is_symlink() or not path.is_file():
        raise SemanticPackageError(f"Invalid semantic file: {relative_path.as_posix()}")
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise SemanticPackageError(
                f"Semantic YAML must contain an object: {relative_path.as_posix()}"
            )
        return model.model_validate(payload)
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as error:
        raise SemanticPackageError(f"Invalid semantic YAML: {relative_path.as_posix()}") from error


def _validate_unique_names(
    entities: tuple[EntityDefinition, ...],
    dimensions: tuple[DimensionDefinition, ...],
    metrics: tuple[MetricDefinition, ...],
    relationships: tuple[RelationshipDefinition, ...],
) -> None:
    seen: set[str] = set()
    duplicates: set[str] = set()
    names = (
        *(entity.name for entity in entities),
        *(dimension.name for dimension in dimensions),
        *(metric.name for metric in metrics),
        *(relationship.name for relationship in relationships),
    )
    for name in names:
        if name in seen:
            duplicates.add(name)
        seen.add(name)
    if duplicates:
        raise SemanticPackageError(
            f"Duplicate canonical semantic names: {', '.join(sorted(duplicates))}"
        )


def _validate_catalog_grounding(
    *,
    manifest: SemanticManifest,
    catalog: DataCatalog,
    entities: tuple[EntityDefinition, ...],
    dimensions: tuple[DimensionDefinition, ...],
    metrics: tuple[MetricDefinition, ...],
    relationships: tuple[RelationshipDefinition, ...],
    glossary_terms: tuple[GlossaryTermDefinition, ...],
) -> None:
    if manifest.catalog_version != catalog.version:
        raise SemanticPackageError("Semantic package does not match its Data Catalog version")

    fields_by_relation = {
        relation.name: {field.name for field in relation.fields} for relation in catalog.relations
    }
    entity_relations = {entity.name: entity.relation for entity in entities}
    for entity in entities:
        _require_field(
            fields_by_relation,
            relation=entity.relation,
            field=entity.identifier,
            owner=entity.name,
        )

    dimensions_by_name = {dimension.name: dimension for dimension in dimensions}
    for dimension in dimensions:
        if dimension.entity not in entity_relations:
            raise SemanticPackageError(
                f"Dimension {dimension.name} references unknown entity {dimension.entity}"
            )
        _require_qualified_field(fields_by_relation, dimension.field, owner=dimension.name)

    for metric in metrics:
        if metric.field is not None:
            _require_qualified_field(fields_by_relation, metric.field, owner=metric.name)
        for grain in metric.grain:
            if grain not in dimensions_by_name:
                raise SemanticPackageError(
                    f"Metric {metric.name} references unknown dimension {grain}"
                )
        for metric_filter in metric.filters:
            _require_qualified_field(fields_by_relation, metric_filter.field, owner=metric.name)

    catalog_relationships = {
        relationship.relationship_id: relationship for relationship in catalog.relationships
    }
    for relationship in relationships:
        if relationship.left_entity not in entity_relations:
            raise SemanticPackageError(
                f"Relationship {relationship.name} references unknown entity "
                f"{relationship.left_entity}"
            )
        if relationship.right_entity not in entity_relations:
            raise SemanticPackageError(
                f"Relationship {relationship.name} references unknown entity "
                f"{relationship.right_entity}"
            )
        catalog_relationship = catalog_relationships.get(relationship.catalog_relationship_id)
        if catalog_relationship is None:
            raise SemanticPackageError(
                f"Relationship {relationship.name} is not approved in the Data Catalog"
            )
        expected_relations = {
            entity_relations[relationship.left_entity],
            entity_relations[relationship.right_entity],
        }
        catalog_relations = {
            catalog_relationship.left_relation,
            catalog_relationship.right_relation,
        }
        if expected_relations != catalog_relations:
            raise SemanticPackageError(
                f"Relationship {relationship.name} does not connect its declared entities"
            )

    asset_names = {
        *(entity.name for entity in entities),
        *(dimension.name for dimension in dimensions),
        *(metric.name for metric in metrics),
        *(relationship.name for relationship in relationships),
    }
    for term in glossary_terms:
        unknown_assets = set(term.related_assets).difference(asset_names)
        if unknown_assets:
            raise SemanticPackageError(
                f"Glossary term {term.term} references unknown assets: "
                f"{', '.join(sorted(unknown_assets))}"
            )


def _require_qualified_field(
    fields_by_relation: dict[str, set[str]],
    qualified_field: str,
    *,
    owner: str,
) -> None:
    relation, field = qualified_field.split(".", maxsplit=1)
    _require_field(fields_by_relation, relation=relation, field=field, owner=owner)


def _require_field(
    fields_by_relation: dict[str, set[str]],
    *,
    relation: str,
    field: str,
    owner: str,
) -> None:
    if relation not in fields_by_relation:
        raise SemanticPackageError(f"Semantic asset {owner} references unknown relation {relation}")
    if field not in fields_by_relation[relation]:
        raise SemanticPackageError(
            f"Semantic asset {owner} references unknown field {relation}.{field}"
        )
