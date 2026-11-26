"""Application boundary tests for classified retrieval indexing."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from text_to_sql_api.application.contracts import IndexRecord, RetrievalQuery
from text_to_sql_api.application.ports import RetrievalStore
from text_to_sql_api.application.retrieval_indexing import RetrievalIndexingService
from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    DataCatalog,
    EvidenceBundle,
    ReviewStatus,
)
from text_to_sql_api.semantic import (
    SemanticIndexingError,
    VerifiedQueryArtifact,
    load_semantic_package,
)

_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


class _RetrievalStoreSpy:
    def __init__(self) -> None:
        self.upserts: list[tuple[IndexRecord, ...]] = []
        self.deletions: list[tuple[str, str, str]] = []

    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        self.upserts.append(records)

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        return EvidenceBundle(bundle_id="unused", workspace_id=query.workspace_id, references=())

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        self.deletions.append((workspace_id, owner_id, version))


@pytest.mark.anyio
async def test_indexes_only_policy_projected_semantics_and_verified_queries() -> None:
    store = _RetrievalStoreSpy()
    service = RetrievalIndexingService(store)
    package = load_semantic_package(_REPOSITORY_ROOT / "semantic", catalog=_demo_catalog())

    await service.index_semantic_package(package)
    await service.index_verified_query(_verified_query())
    await service.remove_version(
        workspace_id="workspace-1",
        owner_id="commerce-semantics",
        version="semantic-v1",
    )

    assert isinstance(store, RetrievalStore)
    assert len(store.upserts[0]) == 4
    assert len(store.upserts[1]) == 1
    assert store.upserts[1][0].kind.value == "verified_query"
    assert store.deletions == [("workspace-1", "commerce-semantics", "semantic-v1")]


@pytest.mark.anyio
async def test_rejects_sensitive_verified_query_before_storage() -> None:
    store = _RetrievalStoreSpy()
    service = RetrievalIndexingService(store)

    with pytest.raises(SemanticIndexingError, match="sensitive values"):
        await service.index_verified_query(
            replace(_verified_query(), contains_sensitive_values=True)
        )

    assert store.upserts == []


def _verified_query() -> VerifiedQueryArtifact:
    return VerifiedQueryArtifact(
        verified_query_id="revenue-by-region",
        workspace_id="workspace-1",
        version="v1",
        question="What is net revenue by region?",
        sql="SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        relation_names=("uploaded_data",),
        review_status=ReviewStatus.APPROVED,
        reviewed_at=datetime(2026, 11, 26, tzinfo=UTC),
        contains_sensitive_values=False,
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
