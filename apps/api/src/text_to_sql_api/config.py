"""Application configuration loaded from environment variables."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated process configuration."""

    model_config = SettingsConfigDict(env_prefix="TEXT_TO_SQL_", extra="ignore")

    app_name: str = "Text-to-SQL Agent API"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:5173"]
    csv_max_rows: int = Field(default=1_000_000, gt=0)
    duckdb_memory_limit_mb: int = Field(default=256, gt=0)
    csv_upload_root: Path = Path("data/uploads")
    csv_max_file_bytes: int = 100 * 1024 * 1024
    query_timeout_seconds: float = 10.0
    query_max_rows: int = 1_000
    ai_provider: (
        Literal[
            "openai", "anthropic", "gemini", "groq", "openrouter", "mistral", "deepseek", "ollama"
        ]
        | None
    ) = None
    ai_model: str | None = None
    ai_api_key: SecretStr | None = None
    ai_ollama_endpoint: str | None = None
    ai_timeout_seconds: float = Field(default=25, gt=0, le=120)
    ai_max_output_tokens: int = Field(default=2048, ge=128, le=8192)
    ai_connect_retries: int = Field(default=1, ge=0, le=2)
    studio_bedrock_model: str | None = None
    app_database_dsn: SecretStr | None = None
