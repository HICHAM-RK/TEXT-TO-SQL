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
