"""Process health contract."""

from typing import Literal, cast

from fastapi import APIRouter, Request
from pydantic import BaseModel

from text_to_sql_api.config import Settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Public liveness response without infrastructure details."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Report process liveness without probing protected dependencies."""

    settings = cast(Settings, request.app.state.settings)
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )
