"""Behavior tests for approval-safe semantic retrieval records."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from text_to_sql_api.domain import ReviewStatus, SemanticDefinitionStatus
from text_to_sql_api.semantic import load_semantic_package
from text_to_sql_api.semantic.indexing import (
    SemanticIndexingError,
    VerifiedQueryArtifact,
    semantic_package_to_index_records,
    verified_query_to_index_record,
)

from .test_semantic_package import _catalog, _write_valid_package


def test_projects_only_approved_semantic_meaning_to_versioned_index_records(
    tmp_path: Path,
) -> None:
    package = load_semantic_package(_write_valid_package(tmp_path), catalog=_catalog())

    records = semantic_package_to_index_records(package)

    assert len(records) == 6
    assert {record.workspace_id for record in records} == {"workspace-1"}
    assert {record.owner_id for record in records} == {"commerce-semantics"}
    assert {record.owner_version for record in records} == {"semantic-v1"}
    assert len({record.record_id for record in records}) == len(records)
    assert all(record.content for record in records)
    assert all("catalog-v1" in dict(record.metadata).values() for record in records)


def test_rejects_drafts_and_sensitive_filter_values_before_indexing(tmp_path: Path) -> None:
    package_root = _write_valid_package(tmp_path)
    manifest = package_root / "manifest.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8")
        .replace("status: approved", "status: draft")
        .replace("approved_at: 2026-11-26T10:00:00Z\n", ""),
        encoding="utf-8",
    )
    draft = load_semantic_package(package_root, catalog=_catalog())
    assert draft.definition_set.status is SemanticDefinitionStatus.DRAFT

    with pytest.raises(SemanticIndexingError, match="approved"):
        semantic_package_to_index_records(draft)

    _write_valid_package(tmp_path)
    metric = package_root / "metrics/net_revenue.yaml"
    metric.write_text(
        metric.read_text(encoding="utf-8").replace(
            "filters: []",
            "filters:\n  - field: customers.segment\n    operator: eq\n"
            "    values: [private-enterprise-tier]",
        ),
        encoding="utf-8",
    )
    catalog = replace(_catalog(), sensitive_fields=frozenset({"customers.segment"}))
    sensitive_package = load_semantic_package(package_root, catalog=catalog)

    with pytest.raises(SemanticIndexingError, match="sensitive filter values"):
        semantic_package_to_index_records(sensitive_package)


def test_projects_only_reviewed_non_sensitive_verified_queries() -> None:
    pending = _verified_query(status=ReviewStatus.PENDING)
    with pytest.raises(SemanticIndexingError, match="approved"):
        verified_query_to_index_record(pending)

    sensitive = replace(
        _verified_query(status=ReviewStatus.APPROVED),
        contains_sensitive_values=True,
    )
    with pytest.raises(SemanticIndexingError, match="sensitive values"):
        verified_query_to_index_record(sensitive)

    record = verified_query_to_index_record(_verified_query(status=ReviewStatus.APPROVED))

    assert record.workspace_id == "workspace-1"
    assert record.kind.value == "verified_query"
    assert record.owner_id == "revenue-by-region"
    assert record.owner_version == "v1"
    assert "SELECT region" in record.content
    assert dict(record.metadata) == {
        "catalog_version": "catalog-v1",
        "relation_names": "uploaded_data",
        "semantic_version": "semantic-v1",
    }


def _verified_query(*, status: ReviewStatus) -> VerifiedQueryArtifact:
    return VerifiedQueryArtifact(
        verified_query_id="revenue-by-region",
        workspace_id="workspace-1",
        version="v1",
        question="What is net revenue by region?",
        sql="SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        relation_names=("uploaded_data",),
        review_status=status,
        reviewed_at=datetime(2026, 11, 26, tzinfo=UTC) if status is ReviewStatus.APPROVED else None,
        contains_sensitive_values=False,
    )
