"""Strict model-output contract for the Plan stage."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

NonEmptyText = Annotated[str, Field(min_length=1)]


class PlanningOutputError(ValueError):
    """Provider output did not satisfy the public Plan contract."""


class PlanningOutput(BaseModel):
    """Provider-proposed structural selections pending catalog validation."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    relation_names: tuple[NonEmptyText, ...] = Field(min_length=1)
    relationship_ids: tuple[NonEmptyText, ...]
    selected_fields: tuple[NonEmptyText, ...] = Field(min_length=1)
    unresolved_assumptions: tuple[NonEmptyText, ...]
    clarification_question: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_clarification_shape(self) -> PlanningOutput:
        if bool(self.unresolved_assumptions) != (self.clarification_question is not None):
            raise ValueError("Plan assumptions require exactly one clarification question")
        return self


def parse_planning_output(content: str) -> PlanningOutput:
    """Parse provider JSON and fail closed without exposing its payload."""

    try:
        return PlanningOutput.model_validate_json(content)
    except ValidationError as error:
        raise PlanningOutputError("Model returned an invalid Plan result") from error
