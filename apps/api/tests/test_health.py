"""Tests for the public process-health contract."""

import httpx
import pytest

from text_to_sql_api.api.main import create_app
from text_to_sql_api.config import Settings


def test_production_requires_durable_application_database() -> None:
    with pytest.raises(ValueError, match="Production requires"):
        create_app(Settings(environment="production"))


@pytest.mark.anyio
async def test_health_returns_public_liveness_contract() -> None:
    transport = httpx.ASGITransport(app=create_app(Settings(environment="test")))

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "Text-to-SQL Agent API",
        "version": "0.1.0",
        "environment": "test",
    }


@pytest.mark.anyio
async def test_settings_exposes_only_effective_workspace_options() -> None:
    config = Settings(
        environment="test",
        query_max_rows=37,
        query_timeout_seconds=4.5,
        csv_max_file_bytes=2048,
        studio_bedrock_model="deployment-model",
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(config)), base_url="http://test"
    ) as client:
        response = await client.get("/api/v1/settings")
        assert response.json() == {
            "max_rows": 37,
            "timeout_seconds": 4.5,
            "csv_max_file_bytes": 2048,
            "metadata_storage": "memory",
            "bedrock_configured": True,
        }
        assert (await client.post("/api/v1/settings", json={"max_rows": 2000})).status_code == 405
