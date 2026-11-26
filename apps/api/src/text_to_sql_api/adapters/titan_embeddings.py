"""Amazon Bedrock Titan implementation of the embedding provider port."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from text_to_sql_api.application.contracts import Embedding

_DEFAULT_MODEL_ID = "amazon.titan-embed-text-v2:0"
_SUPPORTED_DIMENSIONS = frozenset({256, 512, 1024})


@runtime_checkable
class _ResponseBody(Protocol):
    def read(self) -> bytes: ...


class BedrockRuntimeClient(Protocol):
    """Narrow structural seam implemented by a Bedrock Runtime client."""

    def invoke_model(self, **request: object) -> Mapping[str, object]: ...


@dataclass(frozen=True, slots=True)
class TitanEmbeddingProvider:
    """Embed classified text through a pinned Amazon Titan model."""

    client: BedrockRuntimeClient
    model_id: str = _DEFAULT_MODEL_ID
    dimensions: int = 1024
    max_concurrency: int = 8

    def __post_init__(self) -> None:
        if self.dimensions not in _SUPPORTED_DIMENSIONS:
            raise ValueError("Titan embedding dimensions must be 256, 512, or 1024")
        if not self.model_id.strip():
            raise ValueError("Titan model identifier must not be empty")
        if self.max_concurrency <= 0:
            raise ValueError("Titan max concurrency must be positive")

    async def embed(self, texts: tuple[str, ...]) -> tuple[Embedding, ...]:
        """Embed a batch without blocking the application event loop."""

        if not texts:
            return ()
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def embed_one(text: str) -> Embedding:
            async with semaphore:
                return await asyncio.to_thread(self._embed_one, text)

        return tuple(await asyncio.gather(*(embed_one(text) for text in texts)))

    def _embed_one(self, text: str) -> Embedding:
        request_body = json.dumps(
            {
                "inputText": text,
                "dimensions": self.dimensions,
                "normalize": True,
            }
        )
        response = self.client.invoke_model(
            modelId=self.model_id,
            body=request_body,
            contentType="application/json",
            accept="application/json",
        )
        body = response.get("body")
        if not isinstance(body, _ResponseBody):
            raise RuntimeError("Titan returned an invalid embedding response")
        try:
            payload = json.loads(body.read())
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError("Titan returned an invalid embedding response") from error
        if not isinstance(payload, dict):
            raise RuntimeError("Titan returned an invalid embedding response")
        values = payload.get("embedding")
        if (
            not isinstance(values, list)
            or len(values) != self.dimensions
            or any(
                not isinstance(value, (int, float)) or isinstance(value, bool) for value in values
            )
        ):
            raise RuntimeError("Titan returned an invalid embedding response")
        return Embedding(
            values=tuple(float(value) for value in values),
            model_version=f"{self.model_id}:d{self.dimensions}",
        )
