"""Behavior tests for reviewed semantic YAML packages."""

from pathlib import Path

import pytest

from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    CatalogRelationship,
    DataCatalog,
    SemanticDefinitionStatus,
)
from text_to_sql_api.semantic import SemanticPackageError, load_semantic_package


def test_loads_an_approved_catalog_grounded_semantic_package(tmp_path: Path) -> None:
    package_root = _write_valid_package(tmp_path)

    package = load_semantic_package(package_root, catalog=_catalog())

    assert package.definition_set.definition_set_id == "commerce-semantics"
    assert package.definition_set.version == "semantic-v1"
    assert package.definition_set.status is SemanticDefinitionStatus.APPROVED
    assert package.catalog_version == "catalog-v1"
    assert tuple(entity.name for entity in package.entities) == ("customer", "order")
    assert tuple(dimension.name for dimension in package.dimensions) == ("customer_segment",)
    assert tuple(metric.name for metric in package.metrics) == ("net_revenue",)
    assert tuple(relationship.name for relationship in package.relationships) == (
        "orders_to_customers",
    )
    assert tuple(term.term for term in package.glossary_terms) == ("net revenue",)


def test_rejects_unknown_yaml_fields_instead_of_accepting_prompt_like_content(
    tmp_path: Path,
) -> None:
    package_root = _write_valid_package(tmp_path)
    metric = package_root / "metrics/net_revenue.yaml"
    metric.write_text(
        metric.read_text(encoding="utf-8") + "expression: SUM(net_revenue); DROP TABLE customers\n",
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="metrics/net_revenue.yaml"):
        load_semantic_package(package_root, catalog=_catalog())


def test_rejects_duplicate_canonical_names_across_semantic_assets(tmp_path: Path) -> None:
    package_root = _write_valid_package(tmp_path)
    dimension = package_root / "dimensions/customer_segment.yaml"
    dimension.write_text(
        dimension.read_text(encoding="utf-8").replace(
            "name: customer_segment",
            "name: net_revenue",
        ),
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="Duplicate canonical.*net_revenue"):
        load_semantic_package(package_root, catalog=_catalog())


def test_rejects_semantic_versions_and_fields_not_grounded_in_the_catalog(
    tmp_path: Path,
) -> None:
    package_root = _write_valid_package(tmp_path)
    manifest = package_root / "manifest.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace("catalog-v1", "catalog-v2"),
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="does not match its Data Catalog"):
        load_semantic_package(package_root, catalog=_catalog())

    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace("catalog-v2", "catalog-v1"),
        encoding="utf-8",
    )
    metric = package_root / "metrics/net_revenue.yaml"
    metric.write_text(
        metric.read_text(encoding="utf-8").replace("net_revenue\n", "gross_revenue\n"),
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="uploaded_data.gross_revenue"):
        load_semantic_package(package_root, catalog=_catalog())


def test_rejects_invalid_metric_aggregation_and_unapproved_relationship(
    tmp_path: Path,
) -> None:
    package_root = _write_valid_package(tmp_path)
    metric = package_root / "metrics/net_revenue.yaml"
    metric.write_text(
        metric.read_text(encoding="utf-8").replace(
            "aggregation: sum\nfield: uploaded_data.net_revenue\n",
            "aggregation: average\n",
        ),
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="metrics/net_revenue.yaml"):
        load_semantic_package(package_root, catalog=_catalog())

    _write_valid_package(tmp_path)
    relationship = package_root / "relationships/orders_to_customers.yaml"
    relationship.write_text(
        relationship.read_text(encoding="utf-8").replace(
            "rel-orders-customers",
            "rel-unapproved",
        ),
        encoding="utf-8",
    )

    with pytest.raises(SemanticPackageError, match="not approved in the Data Catalog"):
        load_semantic_package(package_root, catalog=_catalog())


def test_draft_semantic_package_remains_non_retrievable(tmp_path: Path) -> None:
    package_root = _write_valid_package(tmp_path)
    manifest = package_root / "manifest.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8")
        .replace("status: approved", "status: draft")
        .replace("approved_at: 2026-11-26T10:00:00Z\n", ""),
        encoding="utf-8",
    )

    package = load_semantic_package(package_root, catalog=_catalog())

    assert package.definition_set.status is SemanticDefinitionStatus.DRAFT
    assert package.definition_set.is_retrievable is False


def test_repository_demo_semantic_package_matches_the_csv_evaluation_catalog() -> None:
    repository_root = Path(__file__).resolve().parents[4]

    package = load_semantic_package(
        repository_root / "semantic",
        catalog=_single_file_catalog(),
    )

    assert package.definition_set.definition_set_id == "demo-csv-semantics"
    assert package.definition_set.is_retrievable is True
    assert tuple(metric.name for metric in package.metrics) == ("net_revenue",)


def _write_valid_package(root: Path) -> Path:
    files = {
        "manifest.yaml": """
definition_set_id: commerce-semantics
workspace_id: workspace-1
version: semantic-v1
catalog_version: catalog-v1
status: approved
approved_at: 2026-11-26T10:00:00Z
""",
        "entities/customer.yaml": """
kind: entity
name: customer
description: A buyer grouped into an approved commercial segment.
relation: customers
identifier: customer_id
synonyms: [client]
""",
        "entities/order.yaml": """
kind: entity
name: order
description: A completed commercial order.
relation: uploaded_data
identifier: order_id
synonyms: [sale]
""",
        "dimensions/customer_segment.yaml": """
kind: dimension
name: customer_segment
description: The approved commercial grouping for a customer.
entity: customer
field: customers.segment
synonyms: [segment]
""",
        "metrics/net_revenue.yaml": """
kind: metric
name: net_revenue
description: Revenue after approved deductions.
aggregation: sum
field: uploaded_data.net_revenue
grain: [customer_segment]
filters: []
synonyms: [revenue]
""",
        "relationships/orders_to_customers.yaml": """
kind: relationship
name: orders_to_customers
description: Each order belongs to one customer.
left_entity: order
right_entity: customer
catalog_relationship_id: rel-orders-customers
cardinality: many_to_one
""",
        "glossary/net_revenue.yaml": """
kind: glossary_term
term: net revenue
definition: Revenue remaining after approved deductions.
synonyms: [recognized revenue]
related_assets: [net_revenue]
""",
    }
    for relative_path, content in files.items():
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.lstrip(), encoding="utf-8")
    return root


def _catalog() -> DataCatalog:
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="customers",
                fields=(
                    CatalogField(name="customer_id", data_type="BIGINT", is_nullable=False),
                    CatalogField(name="segment", data_type="VARCHAR", is_nullable=True),
                ),
                primary_key=("customer_id",),
            ),
            CatalogRelation(
                name="uploaded_data",
                fields=(
                    CatalogField(name="order_id", data_type="BIGINT", is_nullable=False),
                    CatalogField(name="customer_id", data_type="BIGINT", is_nullable=False),
                    CatalogField(name="net_revenue", data_type="DOUBLE", is_nullable=True),
                ),
                primary_key=("order_id",),
            ),
        ),
        relationships=(
            CatalogRelationship(
                relationship_id="rel-orders-customers",
                left_relation="uploaded_data",
                left_fields=("customer_id",),
                right_relation="customers",
                right_fields=("customer_id",),
            ),
        ),
        sensitive_fields=frozenset(),
    )


def _single_file_catalog() -> DataCatalog:
    return DataCatalog(
        source_id="source-demo",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="uploaded_data",
                fields=(
                    CatalogField(name="order_id", data_type="BIGINT", is_nullable=False),
                    CatalogField(name="region", data_type="VARCHAR", is_nullable=True),
                    CatalogField(name="net_revenue", data_type="DOUBLE", is_nullable=True),
                ),
                primary_key=("order_id",),
            ),
        ),
        relationships=(),
        sensitive_fields=frozenset(),
    )
