"""Strict model-output contract for SQL candidate generation."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

NonEmptySql = Annotated[str, Field(min_length=1)]


class SQLGenerationOutputError(ValueError):
    """Provider output did not satisfy the public SQL generation contract."""


class SQLGenerationOutput(BaseModel):
    """One SQL string pending all deterministic validation."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    sql: NonEmptySql


def parse_sql_generation_output(content: str) -> SQLGenerationOutput:
    """Parse provider JSON and fail closed without exposing its payload."""

    try:
        return SQLGenerationOutput.model_validate_json(content)
    except ValidationError as error:
        raise SQLGenerationOutputError("Model returned an invalid SQL generation result") from error
