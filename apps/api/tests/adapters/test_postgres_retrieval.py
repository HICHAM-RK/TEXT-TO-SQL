"""PostgreSQL full-text and pgvector retrieval adapter tests."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest

from text_to_sql_api.adapters.postgres_retrieval import (
    ConnectionFactory,
    PostgresHybridRetrievalStore,
)
from text_to_sql_api.application.contracts import IndexRecord, RetrievalQuery
from text_to_sql_api.domain import EvidenceKind
from text_to_sql_api.retrieval import DeterministicEmbeddingProvider


class _CursorFake:
    def __init__(self, rows: list[tuple[object, ...]]) -> None:
        self._rows = rows

    async def fetchall(self) -> list[tuple[object, ...]]:
        return self._rows


class _ConnectionFake:
    def __init__(self, search_rows: list[tuple[object, ...]] | None = None) -> None:
        self.search_rows = search_rows or []
        self.calls: list[tuple[str, object]] = []

    async def execute(self, query: str, params: object = None) -> _CursorFake:
        self.calls.append((query, params))
        rows = self.search_rows if "WITH scored" in query else []
        return _CursorFake(rows)


def _connection_factory(connection: _ConnectionFake) -> ConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[_ConnectionFake]:
        yield connection

    return factory


def _record(record_id: str = "metric-revenue") -> IndexRecord:
    return IndexRecord(
        record_id=record_id,
        workspace_id="workspace-1",
        owner_id="semantic-set",
        owner_version="v1",
        kind=EvidenceKind.SEMANTIC_DEFINITION,
        content="net revenue by customer region",
        metadata=(("asset_kind", "metric"), ("field", "orders.net_revenue")),
    )


@pytest.mark.anyio
async def test_upserts_embedded_records_and_deletes_one_owner_version() -> None:
    connection = _ConnectionFake()
    store = PostgresHybridRetrievalStore(
        connection_factory=_connection_factory(connection),
        embedding_provider=DeterministicEmbeddingProvider(dimensions=8),
        expected_dimensions=8,
    )

    await store.upsert((_record(),))
    await store.delete_owner_version("workspace-1", "semantic-set", "v1")

    upsert_sql, upsert_params = connection.calls[0]
    assert "INSERT INTO retrieval.index_records" in upsert_sql
    assert "ON CONFLICT (record_id) DO UPDATE" in upsert_sql
    assert isinstance(upsert_params, tuple)
    assert upsert_params[1:5] == (
        "workspace-1",
        "semantic-set",
        "v1",
        EvidenceKind.SEMANTIC_DEFINITION.value,
    )
    delete_sql, delete_params = connection.calls[1]
    assert "DELETE FROM retrieval.index_records" in delete_sql
    assert delete_params == ("workspace-1", "semantic-set", "v1")


@pytest.mark.anyio
async def test_search_uses_workspace_kind_model_filters_and_returns_citations() -> None:
    connection = _ConnectionFake(
        [
            (
                "metric-revenue",
                EvidenceKind.SEMANTIC_DEFINITION.value,
                "semantic-set",
                "v1",
                "net revenue by region",
                '{"asset_kind":"metric","field":"orders.net_revenue"}',
                0.82,
                False,
            ),
            (
                "orders-customers",
                EvidenceKind.SEMANTIC_DEFINITION.value,
                "semantic-set",
                "v1",
                "orders belong to customers",
                '{"asset_kind":"relationship"}',
                0.82,
                True,
            ),
        ]
    )
    store = PostgresHybridRetrievalStore(
        connection_factory=_connection_factory(connection),
        embedding_provider=DeterministicEmbeddingProvider(dimensions=8),
        expected_dimensions=8,
    )

    bundle = await store.search(
        RetrievalQuery(
            workspace_id="workspace-1",
            text="revenue by customer region",
            limit=5,
            kinds=frozenset({EvidenceKind.SEMANTIC_DEFINITION}),
        )
    )

    search_sql, params = connection.calls[0]
    assert "workspace_id = %(workspace_id)s" in search_sql
    assert "content_tsv" in search_sql
    assert "embedding <=> %(embedding)s::vector" in search_sql
    assert "asset_kind" in search_sql
    assert isinstance(params, dict)
    assert params["workspace_id"] == "workspace-1"
    assert params["kinds"] == [EvidenceKind.SEMANTIC_DEFINITION.value]
    assert [reference.reference_id for reference in bundle.references] == [
        "metric-revenue",
        "orders-customers",
    ]
    assert "approved relationship" in bundle.references[1].retrieval_reason.lower()
    assert dict(bundle.references[0].metadata)["field"] == "orders.net_revenue"


@pytest.mark.anyio
async def test_rejects_embedding_dimension_drift_before_database_write() -> None:
    connection = _ConnectionFake()
    store = PostgresHybridRetrievalStore(
        connection_factory=_connection_factory(connection),
        embedding_provider=DeterministicEmbeddingProvider(dimensions=16),
        expected_dimensions=8,
    )

    with pytest.raises(ValueError, match="dimension"):
        await store.upsert((_record(),))
    assert connection.calls == []


@pytest.mark.anyio
async def test_rejects_unbounded_search_before_database_access() -> None:
    connection = _ConnectionFake()
    store = PostgresHybridRetrievalStore(
        connection_factory=_connection_factory(connection),
        embedding_provider=DeterministicEmbeddingProvider(dimensions=8),
        expected_dimensions=8,
    )

    with pytest.raises(ValueError, match="not exceed"):
        await store.search(RetrievalQuery(workspace_id="workspace-1", text="revenue", limit=51))
    assert connection.calls == []
