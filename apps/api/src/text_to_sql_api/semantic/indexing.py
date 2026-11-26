"""Approval and data-classification boundary for semantic retrieval records."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from text_to_sql_api.application.contracts import IndexRecord
from text_to_sql_api.domain import EvidenceKind, ReviewStatus
from text_to_sql_api.semantic.package import SemanticPackage


class SemanticIndexingError(ValueError):
    """Semantic meaning is not eligible for retrieval indexing."""


@dataclass(frozen=True, slots=True)
class VerifiedQueryArtifact:
    """Human-reviewed reusable query classified for retrieval indexing."""

    verified_query_id: str
    workspace_id: str
    version: str
    question: str
    sql: str
    catalog_version: str
    semantic_version: str
    relation_names: tuple[str, ...]
    review_status: ReviewStatus
    reviewed_at: datetime | None
    contains_sensitive_values: bool

    def __post_init__(self) -> None:
        required = (
            self.verified_query_id,
            self.workspace_id,
            self.version,
            self.question,
            self.sql,
            self.catalog_version,
            self.semantic_version,
        )
        if any(not value.strip() for value in required) or not self.relation_names:
            raise ValueError("Verified Query fields must not be empty")
        if self.review_status is ReviewStatus.APPROVED and self.reviewed_at is None:
            raise ValueError("An approved Verified Query requires a review timestamp")
        if self.review_status is not ReviewStatus.APPROVED and self.reviewed_at is not None:
            raise ValueError("Only an approved Verified Query may set a review timestamp")


def semantic_package_to_index_records(package: SemanticPackage) -> tuple[IndexRecord, ...]:
    """Project one approved semantic version into classified retrieval records."""

    if not package.definition_set.is_retrievable:
        raise SemanticIndexingError("Only approved semantic packages may be indexed")
    if any(
        metric_filter.values and metric_filter.field in package.sensitive_fields
        for metric in package.metrics
        for metric_filter in metric.filters
    ):
        raise SemanticIndexingError(
            "Semantic packages with sensitive filter values cannot be indexed"
        )

    records: list[IndexRecord] = []
    for entity in package.entities:
        records.append(
            _record(
                package,
                asset_kind="entity",
                canonical_name=entity.name,
                content=_content(entity.name, entity.description, entity.synonyms, entity.relation),
                metadata=(("relation", entity.relation), ("identifier", entity.identifier)),
            )
        )
    for dimension in package.dimensions:
        records.append(
            _record(
                package,
                asset_kind="dimension",
                canonical_name=dimension.name,
                content=_content(
                    dimension.name,
                    dimension.description,
                    dimension.synonyms,
                    dimension.entity,
                    dimension.field,
                ),
                metadata=(("entity", dimension.entity), ("field", dimension.field)),
            )
        )
    for metric in package.metrics:
        fields = tuple(
            field
            for field in (
                metric.field,
                *(metric_filter.field for metric_filter in metric.filters),
            )
            if field is not None
        )
        records.append(
            _record(
                package,
                asset_kind="metric",
                canonical_name=metric.name,
                content=_content(
                    metric.name,
                    metric.description,
                    metric.synonyms,
                    metric.aggregation.value,
                    *metric.grain,
                    *fields,
                ),
                metadata=(("aggregation", metric.aggregation.value),),
            )
        )
    for relationship in package.relationships:
        records.append(
            _record(
                package,
                asset_kind="relationship",
                canonical_name=relationship.name,
                content=_content(
                    relationship.name,
                    relationship.description,
                    (),
                    relationship.left_entity,
                    relationship.right_entity,
                    relationship.cardinality.value,
                ),
                metadata=(
                    ("left_entity", relationship.left_entity),
                    ("right_entity", relationship.right_entity),
                    ("catalog_relationship_id", relationship.catalog_relationship_id),
                ),
            )
        )
    for term in package.glossary_terms:
        records.append(
            _record(
                package,
                asset_kind="glossary_term",
                canonical_name=term.term,
                content=_content(
                    term.term,
                    term.definition,
                    term.synonyms,
                    *term.related_assets,
                ),
                metadata=(("related_assets", ",".join(term.related_assets)),),
            )
        )
    return tuple(records)


def verified_query_to_index_record(artifact: VerifiedQueryArtifact) -> IndexRecord:
    """Project one reviewed query while rejecting unreviewed or sensitive content."""

    if artifact.review_status is not ReviewStatus.APPROVED:
        raise SemanticIndexingError("Only approved Verified Queries may be indexed")
    if artifact.contains_sensitive_values:
        raise SemanticIndexingError("Verified Queries with sensitive values cannot be indexed")
    identity = ":".join(
        (
            artifact.verified_query_id,
            artifact.version,
            artifact.catalog_version,
            artifact.semantic_version,
        )
    )
    return IndexRecord(
        record_id=sha256(identity.encode()).hexdigest(),
        workspace_id=artifact.workspace_id,
        owner_id=artifact.verified_query_id,
        owner_version=artifact.version,
        kind=EvidenceKind.VERIFIED_QUERY,
        content=f"{artifact.question}\n{artifact.sql}",
        metadata=(
            ("catalog_version", artifact.catalog_version),
            ("relation_names", ",".join(artifact.relation_names)),
            ("semantic_version", artifact.semantic_version),
        ),
    )


def _record(
    package: SemanticPackage,
    *,
    asset_kind: str,
    canonical_name: str,
    content: str,
    metadata: tuple[tuple[str, str], ...],
) -> IndexRecord:
    definition_set = package.definition_set
    identity = ":".join(
        (definition_set.definition_set_id, definition_set.version, asset_kind, canonical_name)
    )
    return IndexRecord(
        record_id=sha256(identity.encode()).hexdigest(),
        workspace_id=definition_set.workspace_id,
        owner_id=definition_set.definition_set_id,
        owner_version=definition_set.version,
        kind=EvidenceKind.SEMANTIC_DEFINITION,
        content=content,
        metadata=(
            ("asset_kind", asset_kind),
            ("canonical_name", canonical_name),
            ("catalog_version", package.catalog_version),
            *metadata,
        ),
    )


def _content(
    name: str,
    description: str,
    synonyms: Iterable[str],
    *structural_terms: str,
) -> str:
    parts = (name, description, *synonyms, *structural_terms)
    return "\n".join(part for part in parts if part)
