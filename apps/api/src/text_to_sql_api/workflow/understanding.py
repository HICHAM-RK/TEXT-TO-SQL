"""Strict model-output contract for the Understand stage."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from text_to_sql_api.domain import Intent

NonEmptyText = Annotated[str, Field(min_length=1)]


class UnderstandingOutputError(ValueError):
    """Provider output did not satisfy the public Understand contract."""


class UnderstandingDecision(StrEnum):
    """Permitted outcomes of interpreting one user question."""

    ANSWERABLE = "answerable"
    CLARIFY = "clarify"
    ABSTAIN = "abstain"


class _StrictOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class IntentOutput(_StrictOutput):
    """Displayable Intent fields accepted from a provider."""

    entities: tuple[NonEmptyText, ...]
    metrics: tuple[NonEmptyText, ...]
    dimensions: tuple[NonEmptyText, ...]
    filters: tuple[NonEmptyText, ...]
    time_scope: NonEmptyText | None
    expected_grain: NonEmptyText | None
    output_shape: NonEmptyText
    unresolved_terms: tuple[NonEmptyText, ...]

    def to_domain(self) -> Intent:
        return Intent(
            entities=self.entities,
            metrics=self.metrics,
            dimensions=self.dimensions,
            filters=self.filters,
            time_scope=self.time_scope,
            expected_grain=self.expected_grain,
            output_shape=self.output_shape,
            unresolved_terms=self.unresolved_terms,
        )


class UnderstandingOutput(_StrictOutput):
    """Strict, non-reasoning outcome from the Understand stage."""

    decision: UnderstandingDecision
    intent: IntentOutput | None
    clarification_question: NonEmptyText | None
    abstention_reason: NonEmptyText | None

    @model_validator(mode="after")
    def validate_decision_shape(self) -> UnderstandingOutput:
        if self.decision is UnderstandingDecision.CLARIFY and (
            self.intent is None
            or not self.intent.unresolved_terms
            or self.clarification_question is None
            or self.abstention_reason is not None
        ):
            raise ValueError("Clarification requires unresolved terms and one question")
        if self.decision is UnderstandingDecision.ANSWERABLE and (
            self.intent is None
            or self.intent.unresolved_terms
            or self.clarification_question is not None
            or self.abstention_reason is not None
        ):
            raise ValueError("An answerable result requires a resolved Intent")
        if self.decision is UnderstandingDecision.ABSTAIN and (
            self.intent is not None
            or self.clarification_question is not None
            or self.abstention_reason is None
        ):
            raise ValueError("Abstention requires one displayable reason")
        return self


def parse_understanding_output(content: str) -> UnderstandingOutput:
    """Parse provider JSON and fail closed without exposing its payload."""

    try:
        return UnderstandingOutput.model_validate_json(content)
    except ValidationError as error:
        raise UnderstandingOutputError("Model returned an invalid Understand result") from error
