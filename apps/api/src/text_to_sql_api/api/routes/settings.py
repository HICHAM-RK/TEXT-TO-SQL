"""Non-secret, effective settings displayed in the local workspace."""

from typing import Literal, cast

from fastapi import APIRouter, Request
from pydantic import BaseModel

from text_to_sql_api.config import Settings

router = APIRouter(tags=["settings"])


class WorkspaceSettings(BaseModel):
    max_rows: int
    timeout_seconds: float
    csv_max_file_bytes: int
    metadata_storage: Literal["memory", "postgresql"]
    bedrock_configured: bool


@router.get("/settings")
def workspace_settings(request: Request) -> WorkspaceSettings:
    config = cast(Settings, request.app.state.settings)
    return WorkspaceSettings(
        max_rows=config.query_max_rows,
        timeout_seconds=config.query_timeout_seconds,
        csv_max_file_bytes=config.csv_max_file_bytes,
        metadata_storage="postgresql" if config.app_database_dsn else "memory",
        bedrock_configured=bool(config.studio_bedrock_model),
    )
