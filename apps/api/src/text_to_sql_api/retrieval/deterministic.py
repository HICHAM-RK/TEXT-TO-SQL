"""Deterministic embeddings for local development and repeatable evaluations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from math import sqrt

from text_to_sql_api.application.contracts import Embedding

_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")


@dataclass(slots=True)
class DeterministicEmbeddingProvider:
    """Create stable hashed token vectors without network or model access."""

    dimensions: int = 64

    async def embed(self, texts: tuple[str, ...]) -> tuple[Embedding, ...]:
        """Embed each text into a normalized, versioned hashing vector."""

        if self.dimensions <= 0:
            raise ValueError("Embedding dimensions must be positive")
        return tuple(self._embed_one(text) for text in texts)

    def _embed_one(self, text: str) -> Embedding:
        values = [0.0] * self.dimensions
        for token in _TOKEN_PATTERN.findall(text.casefold()):
            digest = sha256(token.encode()).digest()
            index = int.from_bytes(digest[:8], "big") % self.dimensions
            sign = 1.0 if digest[8] % 2 == 0 else -1.0
            values[index] += sign
        magnitude = sqrt(sum(value * value for value in values))
        if magnitude:
            values = [value / magnitude for value in values]
        return Embedding(
            values=tuple(values),
            model_version=f"deterministic-hash-v1-d{self.dimensions}",
        )
