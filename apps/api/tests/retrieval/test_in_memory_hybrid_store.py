"""Contract tests for deterministic hybrid retrieval."""

import pytest

from text_to_sql_api.application.contracts import IndexRecord, RetrievalQuery
from text_to_sql_api.domain import EvidenceKind
from text_to_sql_api.retrieval.deterministic import DeterministicEmbeddingProvider
from text_to_sql_api.retrieval.in_memory import InMemoryHybridRetrievalStore


def _record(
    record_id: str,
    *,
    workspace_id: str = "workspace-1",
    owner_id: str = "semantic-set",
    owner_version: str = "v1",
    kind: EvidenceKind = EvidenceKind.SEMANTIC_DEFINITION,
    content: str,
    metadata: tuple[tuple[str, str], ...] = (),
) -> IndexRecord:
    return IndexRecord(
        record_id=record_id,
        workspace_id=workspace_id,
        owner_id=owner_id,
        owner_version=owner_version,
        kind=kind,
        content=content,
        metadata=metadata,
    )


@pytest.mark.anyio
async def test_hybrid_search_is_deterministic_versioned_and_workspace_scoped() -> None:
    store = InMemoryHybridRetrievalStore(DeterministicEmbeddingProvider(dimensions=32))
    await store.upsert(
        (
            _record("revenue", content="net revenue sales after discounts"),
            _record("orders", content="order volume and order count"),
            _record(
                "other-workspace",
                workspace_id="workspace-2",
                content="net revenue sales after discounts",
            ),
        )
    )
    query = RetrievalQuery(workspace_id="workspace-1", text="net sales revenue", limit=2)

    first = await store.search(query)
    second = await store.search(query)

    assert first == second
    assert first.workspace_id == "workspace-1"
    assert [reference.reference_id for reference in first.references] == ["revenue", "orders"]
    assert all(reference.version == "v1" for reference in first.references)
    assert all(reference.retrieval_reason for reference in first.references)
    assert all(0.0 <= reference.relevance_score <= 1.0 for reference in first.references)
    assert "other-workspace" not in {reference.reference_id for reference in first.references}


@pytest.mark.anyio
async def test_filters_by_evidence_kind_and_deletes_only_the_requested_owner_version() -> None:
    store = InMemoryHybridRetrievalStore(DeterministicEmbeddingProvider())
    await store.upsert(
        (
            _record("semantic-v1", content="regional revenue"),
            _record(
                "verified-v1",
                owner_id="verified-query",
                kind=EvidenceKind.VERIFIED_QUERY,
                content="regional revenue approved query",
            ),
            _record(
                "verified-v2",
                owner_id="verified-query",
                owner_version="v2",
                kind=EvidenceKind.VERIFIED_QUERY,
                content="regional revenue approved query",
            ),
            _record(
                "verified-other-workspace",
                workspace_id="workspace-2",
                owner_id="verified-query",
                kind=EvidenceKind.VERIFIED_QUERY,
                content="regional revenue approved query",
            ),
        )
    )
    await store.delete_owner_version("workspace-1", "verified-query", "v1")

    bundle = await store.search(
        RetrievalQuery(
            workspace_id="workspace-1",
            text="regional revenue",
            limit=5,
            kinds=frozenset({EvidenceKind.VERIFIED_QUERY}),
        )
    )

    assert [reference.reference_id for reference in bundle.references] == ["verified-v2"]
    other_workspace = await store.search(
        RetrievalQuery(workspace_id="workspace-2", text="regional revenue", limit=5)
    )
    assert [reference.reference_id for reference in other_workspace.references] == [
        "verified-other-workspace"
    ]


@pytest.mark.anyio
async def test_expands_an_approved_relationship_for_retrieved_entities() -> None:
    store = InMemoryHybridRetrievalStore(DeterministicEmbeddingProvider())
    await store.upsert(
        (
            _record(
                "sales-entity",
                content="sales purchases transaction revenue",
                metadata=(("asset_kind", "entity"), ("canonical_name", "sale")),
            ),
            _record(
                "customer-entity",
                content="customers buyers accounts",
                metadata=(("asset_kind", "entity"), ("canonical_name", "customer")),
            ),
            _record(
                "sale-customer-relationship",
                content="sales belong to customers",
                metadata=(
                    ("asset_kind", "relationship"),
                    ("canonical_name", "sale_customer"),
                    ("left_entity", "sale"),
                    ("right_entity", "customer"),
                    ("catalog_relationship_id", "sales_customer_fk"),
                ),
            ),
        )
    )

    bundle = await store.search(
        RetrievalQuery(
            workspace_id="workspace-1",
            text="revenue by buyer account",
            limit=3,
        )
    )

    relationship = next(
        reference
        for reference in bundle.references
        if reference.reference_id == "sale-customer-relationship"
    )
    assert "approved relationship" in relationship.retrieval_reason.lower()


@pytest.mark.anyio
async def test_rejects_invalid_queries_and_provider_dimension_drift() -> None:
    provider = DeterministicEmbeddingProvider(dimensions=8)
    store = InMemoryHybridRetrievalStore(provider)
    await store.upsert((_record("revenue", content="revenue"),))

    with pytest.raises(ValueError, match="positive"):
        await store.search(RetrievalQuery(workspace_id="workspace-1", text="revenue", limit=0))
    with pytest.raises(ValueError, match="not exceed"):
        await store.search(RetrievalQuery(workspace_id="workspace-1", text="revenue", limit=51))

    provider.dimensions = 16
    with pytest.raises(ValueError, match="dimension"):
        await store.search(RetrievalQuery(workspace_id="workspace-1", text="revenue", limit=1))
