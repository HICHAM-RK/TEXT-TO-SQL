"""PostgreSQL full-text and pgvector implementation of retrieval storage."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from hashlib import sha256
from typing import Protocol

from text_to_sql_api.application.contracts import (
    MAX_RETRIEVAL_RESULTS,
    Embedding,
    IndexRecord,
    RetrievalQuery,
)
from text_to_sql_api.application.ports import EmbeddingProvider
from text_to_sql_api.domain import EvidenceBundle, EvidenceKind, EvidenceReference

type RetrievalRow = tuple[str, str, str, str, str, str, float, bool]


class AsyncCursor(Protocol):
    async def fetchall(self) -> list[tuple[object, ...]]: ...


class AsyncConnection(Protocol):
    async def execute(
        self,
        query: str,
        params: object = None,
    ) -> AsyncCursor: ...


type ConnectionFactory = Callable[[], AbstractAsyncContextManager[AsyncConnection]]

_UPSERT_SQL = """
INSERT INTO retrieval.index_records (
    record_id, workspace_id, owner_id, owner_version, kind,
    content, metadata, embedding, model_version
)
VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::vector, %s)
ON CONFLICT (record_id) DO UPDATE SET
    workspace_id = EXCLUDED.workspace_id,
    owner_id = EXCLUDED.owner_id,
    owner_version = EXCLUDED.owner_version,
    kind = EXCLUDED.kind,
    content = EXCLUDED.content,
    metadata = EXCLUDED.metadata,
    embedding = EXCLUDED.embedding,
    model_version = EXCLUDED.model_version
"""

_SEARCH_SQL = """
WITH scored AS (
    SELECT
        record_id,
        kind,
        owner_id,
        owner_version,
        content,
        metadata,
        (
            0.6 * ts_rank_cd(content_tsv, plainto_tsquery('simple', %(query_text)s))
            + 0.4 * GREATEST(0, 1 - (embedding <=> %(embedding)s::vector))
        ) AS score
    FROM retrieval.index_records
    WHERE workspace_id = %(workspace_id)s
      AND model_version = %(model_version)s
      AND kind = ANY(%(kinds)s)
),
primary_matches AS (
    SELECT *, FALSE AS is_expanded
    FROM scored
    WHERE COALESCE(metadata->>'asset_kind', '') <> 'relationship'
    ORDER BY score DESC, record_id
    LIMIT %(limit)s
),
selected_entities AS (
    SELECT metadata->>'canonical_name' AS entity_name
    FROM primary_matches
    WHERE metadata->>'asset_kind' = 'entity'
),
expanded_relationships AS (
    SELECT
        scored.record_id,
        scored.kind,
        scored.owner_id,
        scored.owner_version,
        scored.content,
        scored.metadata,
        COALESCE((SELECT MAX(score) FROM primary_matches), scored.score) AS score,
        TRUE AS is_expanded
    FROM scored
    WHERE scored.metadata->>'asset_kind' = 'relationship'
      AND (
          scored.metadata->>'left_entity' IN (SELECT entity_name FROM selected_entities)
          OR scored.metadata->>'right_entity' IN (SELECT entity_name FROM selected_entities)
      )
),
combined AS (
    SELECT * FROM primary_matches
    UNION ALL
    SELECT * FROM expanded_relationships
),
chosen AS (
    SELECT *
    FROM combined
    ORDER BY is_expanded DESC, score DESC, record_id
    LIMIT %(limit)s
)
SELECT record_id, kind, owner_id, owner_version, content, metadata::text, score, is_expanded
FROM chosen
ORDER BY is_expanded, score DESC, record_id
"""

_DELETE_SQL = """
DELETE FROM retrieval.index_records
WHERE workspace_id = %s AND owner_id = %s AND owner_version = %s
"""


class PostgresHybridRetrievalStore:
    """Store classified records behind a retrieval-only PostgreSQL connection."""

    def __init__(
        self,
        *,
        connection_factory: ConnectionFactory,
        embedding_provider: EmbeddingProvider,
        expected_dimensions: int = 1024,
    ) -> None:
        if expected_dimensions <= 0:
            raise ValueError("Expected embedding dimensions must be positive")
        self._connection_factory = connection_factory
        self._embedding_provider = embedding_provider
        self._expected_dimensions = expected_dimensions

    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        """Embed and transactionally upsert classified records."""

        if not records:
            return
        embeddings = await self._embedding_provider.embed(
            tuple(record.content for record in records)
        )
        self._validate_embeddings(embeddings, expected_count=len(records))
        async with self._connection_factory() as connection:
            for record, embedding in zip(records, embeddings, strict=True):
                await connection.execute(_UPSERT_SQL, _upsert_params(record, embedding))

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        """Run workspace-filtered hybrid search and approved relationship expansion."""

        if query.limit <= 0:
            raise ValueError("Retrieval query limit must be positive")
        if query.limit > MAX_RETRIEVAL_RESULTS:
            raise ValueError(f"Retrieval query limit must not exceed {MAX_RETRIEVAL_RESULTS}")
        if not query.text.strip():
            raise ValueError("Retrieval query text must not be empty")
        embeddings = await self._embedding_provider.embed((query.text,))
        self._validate_embeddings(embeddings, expected_count=1)
        embedding = embeddings[0]
        kinds = sorted(kind.value for kind in (query.kinds or frozenset(EvidenceKind)))
        params = {
            "workspace_id": query.workspace_id,
            "query_text": query.text,
            "embedding": _vector_literal(embedding),
            "kinds": kinds,
            "model_version": embedding.model_version,
            "limit": query.limit,
        }
        async with self._connection_factory() as connection:
            cursor = await connection.execute(_SEARCH_SQL, params)
            raw_rows = await cursor.fetchall()
        rows = tuple(_parse_row(row) for row in raw_rows)
        references = tuple(_reference(row) for row in rows)
        identity = "|".join(
            (query.workspace_id, query.text, *(ref.reference_id for ref in references))
        )
        return EvidenceBundle(
            bundle_id=sha256(identity.encode()).hexdigest(),
            workspace_id=query.workspace_id,
            references=references,
        )

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        """Delete all records owned by one immutable artifact version."""

        async with self._connection_factory() as connection:
            await connection.execute(_DELETE_SQL, (workspace_id, owner_id, version))

    def _validate_embeddings(
        self,
        embeddings: tuple[Embedding, ...],
        *,
        expected_count: int,
    ) -> None:
        if len(embeddings) != expected_count:
            raise ValueError("Embedding provider returned an unexpected number of vectors")
        if any(len(embedding.values) != self._expected_dimensions for embedding in embeddings):
            raise ValueError("Embedding dimension does not match the retrieval index")
        if len({embedding.model_version for embedding in embeddings}) > 1:
            raise ValueError("Embedding provider returned mixed model versions")


def _upsert_params(record: IndexRecord, embedding: Embedding) -> tuple[object, ...]:
    return (
        record.record_id,
        record.workspace_id,
        record.owner_id,
        record.owner_version,
        record.kind.value,
        record.content,
        json.dumps(dict(record.metadata), sort_keys=True),
        _vector_literal(embedding),
        embedding.model_version,
    )


def _vector_literal(embedding: Embedding) -> str:
    return "[" + ",".join(format(value, ".17g") for value in embedding.values) + "]"


def _parse_row(row: tuple[object, ...]) -> RetrievalRow:
    if len(row) != 8:
        raise RuntimeError("PostgreSQL retrieval returned an invalid row")
    record_id, kind, owner_id, owner_version, content, metadata, score, is_expanded = row
    strings = tuple(
        _require_row_string(value)
        for value in (record_id, kind, owner_id, owner_version, content, metadata)
    )
    if (
        not isinstance(score, (int, float))
        or isinstance(score, bool)
        or not isinstance(is_expanded, bool)
    ):
        raise RuntimeError("PostgreSQL retrieval returned an invalid row")
    return (
        strings[0],
        strings[1],
        strings[2],
        strings[3],
        strings[4],
        strings[5],
        float(score),
        is_expanded,
    )


def _require_row_string(value: object) -> str:
    if not isinstance(value, str):
        raise RuntimeError("PostgreSQL retrieval returned an invalid row")
    return value


def _reference(row: RetrievalRow) -> EvidenceReference:
    record_id, kind, owner_id, owner_version, content, metadata_json, score, expanded = row
    try:
        raw_metadata = json.loads(metadata_json)
    except json.JSONDecodeError as error:
        raise RuntimeError("PostgreSQL retrieval returned invalid metadata") from error
    if not isinstance(raw_metadata, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in raw_metadata.items()
    ):
        raise RuntimeError("PostgreSQL retrieval returned invalid metadata")
    metadata: Mapping[str, str] = raw_metadata
    reason = (
        "Expanded from an approved relationship connected to retrieved entities"
        if expanded
        else "Hybrid PostgreSQL full-text and vector match"
    )
    return EvidenceReference(
        reference_id=record_id,
        kind=EvidenceKind(kind),
        owner_id=owner_id,
        version=owner_version,
        excerpt=content[:280],
        retrieval_reason=reason,
        relevance_score=min(1.0, max(0.0, score)),
        metadata=tuple(sorted(metadata.items())),
    )
