"""Semantic package lifecycle registry behavior tests."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from text_to_sql_api.application.semantic_registry import (
    SemanticPackageNotFoundError,
    SemanticPackageRegistry,
    SemanticVersionConflictError,
)
from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    DataCatalog,
    InvalidTransitionError,
    SemanticDefinitionSet,
)
from text_to_sql_api.semantic import EntityDefinition, load_semantic_package

_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


def test_registers_approves_and_resolves_one_exact_semantic_version() -> None:
    loaded = load_semantic_package(_REPOSITORY_ROOT / "semantic", catalog=_demo_catalog())
    draft = replace(
        loaded,
        definition_set=SemanticDefinitionSet.create(
            definition_set_id="demo-csv-semantics",
            workspace_id="local-workspace",
            version="semantic-v2",
        ),
    )
    registry = SemanticPackageRegistry()

    assert registry.register(draft) is draft
    assert registry.register(draft) is draft
    approved = registry.approve(
        workspace_id="local-workspace",
        definition_set_id="demo-csv-semantics",
        version="semantic-v2",
        approved_at=datetime(2026, 11, 26, tzinfo=UTC),
    )

    assert approved.definition_set.is_retrievable is True
    assert (
        registry.get(
            workspace_id="local-workspace",
            definition_set_id="demo-csv-semantics",
            version="semantic-v2",
        )
        is approved
    )
    with pytest.raises(InvalidTransitionError, match="Only a draft"):
        registry.approve(
            workspace_id="local-workspace",
            definition_set_id="demo-csv-semantics",
            version="semantic-v2",
            approved_at=datetime(2026, 11, 26, tzinfo=UTC),
        )


def test_rejects_version_reuse_and_cross_workspace_lookup() -> None:
    package = load_semantic_package(_REPOSITORY_ROOT / "semantic", catalog=_demo_catalog())
    registry = SemanticPackageRegistry()
    registry.register(package)
    changed = replace(
        package,
        entities=(
            EntityDefinition(
                kind="entity",
                name="sale",
                description="Changed meaning must use a new version.",
                relation="uploaded_data",
                identifier="order_id",
            ),
        ),
    )

    with pytest.raises(SemanticVersionConflictError, match="cannot be reused"):
        registry.register(changed)
    with pytest.raises(SemanticPackageNotFoundError, match="not found"):
        registry.get(
            workspace_id="another-workspace",
            definition_set_id="demo-csv-semantics",
            version="semantic-v1",
        )


def _demo_catalog() -> DataCatalog:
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
