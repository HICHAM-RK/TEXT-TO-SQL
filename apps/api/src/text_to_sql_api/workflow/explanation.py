"""Strict model-output contract for user-safe SQL explanations."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

NonEmptyText = Annotated[str, Field(min_length=1)]


class ExplanationOutputError(ValueError):
    """Provider output did not satisfy the public explanation contract."""


class ExplanationOutput(BaseModel):
    """Displayable explanation fields with no hidden reasoning channel."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    summary: NonEmptyText
    assumptions: tuple[NonEmptyText, ...]
    validation_summary: NonEmptyText


def parse_explanation_output(content: str) -> ExplanationOutput:
    """Parse provider JSON and fail closed without exposing its payload."""

    try:
        return ExplanationOutput.model_validate_json(content)
    except ValidationError as error:
        raise ExplanationOutputError("Model returned an invalid explanation result") from error
