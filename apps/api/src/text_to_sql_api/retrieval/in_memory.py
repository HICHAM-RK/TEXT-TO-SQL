"""Process-local hybrid retrieval used by deterministic tests and evaluations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from math import sqrt

from text_to_sql_api.application.contracts import (
    MAX_RETRIEVAL_RESULTS,
    Embedding,
    IndexRecord,
    RetrievalQuery,
)
from text_to_sql_api.application.ports import EmbeddingProvider
from text_to_sql_api.domain import EvidenceBundle, EvidenceReference

_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True, slots=True)
class _StoredRecord:
    record: IndexRecord
    embedding: Embedding


@dataclass(frozen=True, slots=True)
class _RankedRecord:
    stored: _StoredRecord
    score: float
    reason: str


class InMemoryHybridRetrievalStore:
    """Hybrid lexical/vector store with mandatory workspace isolation."""

    def __init__(self, embedding_provider: EmbeddingProvider) -> None:
        self._embedding_provider = embedding_provider
        self._records: dict[str, _StoredRecord] = {}

    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        """Embed and replace records by stable record identifier."""

        embeddings = await self._embedding_provider.embed(
            tuple(record.content for record in records)
        )
        if len(embeddings) != len(records):
            raise ValueError("Embedding provider returned an unexpected number of vectors")
        self._validate_embedding_batch(embeddings)
        for record, embedding in zip(records, embeddings, strict=True):
            self._records[record.record_id] = _StoredRecord(record=record, embedding=embedding)

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        """Return deterministic citations from one workspace and allowed evidence kinds."""

        if query.limit <= 0:
            raise ValueError("Retrieval query limit must be positive")
        if query.limit > MAX_RETRIEVAL_RESULTS:
            raise ValueError(f"Retrieval query limit must not exceed {MAX_RETRIEVAL_RESULTS}")
        if not query.text.strip():
            raise ValueError("Retrieval query text must not be empty")
        query_embeddings = await self._embedding_provider.embed((query.text,))
        if len(query_embeddings) != 1:
            raise ValueError("Embedding provider returned an unexpected number of vectors")
        query_embedding = query_embeddings[0]

        eligible = tuple(
            stored
            for stored in self._records.values()
            if stored.record.workspace_id == query.workspace_id
            and (not query.kinds or stored.record.kind in query.kinds)
        )
        self._validate_query_embedding(query_embedding, eligible)
        ranked = self._rank_primary(query.text, query_embedding, eligible)
        selected = ranked[: query.limit]
        expanded = self._expand_relationships(selected, eligible, query.limit)
        references = tuple(self._reference(item) for item in expanded)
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
        """Delete exactly one workspace-owned artifact version."""

        self._records = {
            record_id: stored
            for record_id, stored in self._records.items()
            if not (
                stored.record.workspace_id == workspace_id
                and stored.record.owner_id == owner_id
                and stored.record.owner_version == version
            )
        }

    @staticmethod
    def _validate_embedding_batch(embeddings: tuple[Embedding, ...]) -> None:
        if not embeddings:
            return
        dimensions = len(embeddings[0].values)
        model_version = embeddings[0].model_version
        if dimensions == 0:
            raise ValueError("Embedding vectors must have a positive dimension")
        if any(
            len(embedding.values) != dimensions or embedding.model_version != model_version
            for embedding in embeddings
        ):
            raise ValueError("Embedding provider returned inconsistent dimensions or versions")

    @staticmethod
    def _validate_query_embedding(
        query_embedding: Embedding,
        eligible: tuple[_StoredRecord, ...],
    ) -> None:
        for stored in eligible:
            if len(stored.embedding.values) != len(query_embedding.values):
                raise ValueError("Query embedding dimension does not match indexed records")
            if stored.embedding.model_version != query_embedding.model_version:
                raise ValueError("Query embedding version does not match indexed records")

    @staticmethod
    def _rank_primary(
        query_text: str,
        query_embedding: Embedding,
        eligible: tuple[_StoredRecord, ...],
    ) -> tuple[_RankedRecord, ...]:
        query_tokens = _tokens(query_text)
        ranked: list[_RankedRecord] = []
        for stored in eligible:
            if dict(stored.record.metadata).get("asset_kind") == "relationship":
                continue
            lexical = _lexical_score(query_tokens, _tokens(stored.record.content))
            vector = max(0.0, _cosine(query_embedding.values, stored.embedding.values))
            score = 0.6 * lexical + 0.4 * vector
            reason = f"Hybrid match: lexical={lexical:.3f}, vector={vector:.3f}"
            ranked.append(_RankedRecord(stored=stored, score=score, reason=reason))
        return tuple(sorted(ranked, key=lambda item: (-item.score, item.stored.record.record_id)))

    @staticmethod
    def _expand_relationships(
        selected: tuple[_RankedRecord, ...],
        eligible: tuple[_StoredRecord, ...],
        limit: int,
    ) -> tuple[_RankedRecord, ...]:
        selected_entities = {
            metadata["canonical_name"]
            for item in selected
            if (metadata := dict(item.stored.record.metadata)).get("asset_kind") == "entity"
            and "canonical_name" in metadata
        }
        if not selected_entities or limit < 2:
            return selected
        expansions: list[_RankedRecord] = []
        for stored in eligible:
            metadata = dict(stored.record.metadata)
            if metadata.get("asset_kind") != "relationship":
                continue
            endpoints = {metadata.get("left_entity"), metadata.get("right_entity")}
            if not selected_entities.intersection(endpoints):
                continue
            expansions.append(
                _RankedRecord(
                    stored=stored,
                    score=max((item.score for item in selected), default=0.0),
                    reason="Expanded from an approved relationship connected to retrieved entities",
                )
            )
        expansions.sort(key=lambda item: item.stored.record.record_id)
        if not expansions:
            return selected
        combined = (*selected, *expansions)
        if len(combined) <= limit:
            return combined
        return (*selected[: limit - 1], expansions[0])

    @staticmethod
    def _reference(item: _RankedRecord) -> EvidenceReference:
        record = item.stored.record
        return EvidenceReference(
            reference_id=record.record_id,
            kind=record.kind,
            owner_id=record.owner_id,
            version=record.owner_version,
            excerpt=record.content[:280],
            retrieval_reason=item.reason,
            relevance_score=min(1.0, max(0.0, item.score)),
            metadata=record.metadata,
        )


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_TOKEN_PATTERN.findall(text.casefold()))


def _lexical_score(query_tokens: frozenset[str], content_tokens: frozenset[str]) -> float:
    if not query_tokens or not content_tokens:
        return 0.0
    return len(query_tokens.intersection(content_tokens)) / len(query_tokens.union(content_tokens))


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (left_norm * right_norm)
