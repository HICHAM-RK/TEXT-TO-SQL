"""Amazon Titan embedding adapter boundary tests."""

import json

import pytest

from text_to_sql_api.adapters.titan_embeddings import TitanEmbeddingProvider


class _Body:
    def __init__(self, payload: object) -> None:
        self._payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self._payload


class _BedrockClientFake:
    def __init__(self, responses: list[object]) -> None:
        self._responses = responses
        self.requests: list[dict[str, object]] = []

    def invoke_model(self, **request: object) -> dict[str, object]:
        self.requests.append(request)
        return {"body": _Body(self._responses.pop(0))}


@pytest.mark.anyio
async def test_embeds_text_with_pinned_titan_model_and_dimensions() -> None:
    first = [float(index) / 256 for index in range(256)]
    second = list(reversed(first))
    client = _BedrockClientFake(
        [
            {"embedding": first},
            {"embedding": second},
        ]
    )
    provider = TitanEmbeddingProvider(client=client, dimensions=256)

    embeddings = await provider.embed(("net revenue", "customer region"))

    assert embeddings[0].values == tuple(first)
    assert embeddings[1].values == tuple(second)
    assert {embedding.model_version for embedding in embeddings} == {
        "amazon.titan-embed-text-v2:0:d256"
    }
    assert len(client.requests) == 2
    request = client.requests[0]
    assert request["modelId"] == "amazon.titan-embed-text-v2:0"
    assert request["contentType"] == "application/json"
    assert json.loads(str(request["body"])) == {
        "inputText": "net revenue",
        "dimensions": 256,
        "normalize": True,
    }


@pytest.mark.anyio
async def test_rejects_invalid_configuration_or_malformed_provider_output() -> None:
    with pytest.raises(ValueError, match="dimensions"):
        TitanEmbeddingProvider(client=_BedrockClientFake([]), dimensions=3)
    with pytest.raises(ValueError, match="concurrency"):
        TitanEmbeddingProvider(client=_BedrockClientFake([]), max_concurrency=0)

    provider = TitanEmbeddingProvider(
        client=_BedrockClientFake([{"embedding": [0.1, 0.2]}]),
        dimensions=256,
    )
    with pytest.raises(RuntimeError, match="invalid embedding response"):
        await provider.embed(("revenue",))


@pytest.mark.anyio
async def test_empty_embedding_batch_does_not_call_provider() -> None:
    client = _BedrockClientFake([])
    provider = TitanEmbeddingProvider(client=client)

    assert await provider.embed(()) == ()
    assert client.requests == []
