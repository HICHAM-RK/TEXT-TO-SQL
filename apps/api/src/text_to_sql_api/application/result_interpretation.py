"""Model-selected observations rendered from verified, bounded result statistics."""

import json
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from text_to_sql_api.application.contracts import ModelTask, QueryResultPage
from text_to_sql_api.application.ports import ModelProvider
from text_to_sql_api.domain import EvidenceBundle


class ObservationChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    column: int = Field(ge=0)
    observation: Literal["range", "maximum", "minimum"]


async def interpret_result(provider: ModelProvider, question: str, page: QueryResultPage) -> str:
    """Share numeric summaries only and render numbers locally."""
    if page.has_more or not page.rows:
        raise ValueError("AI interpretation needs a complete result of up to 200 rows.")
    measures: dict[int, tuple[Decimal, Decimal]] = {}
    for index in range(len(page.columns)):
        values = [row[index] for row in page.rows]
        numeric = [
            Decimal(str(value))
            for value in values
            if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
        ]
        if len(numeric) == len(values) and all(value.is_finite() for value in numeric):
            measures[index] = (min(numeric), max(numeric))
    if not measures:
        raise ValueError("This result has no complete numeric column to interpret.")
    summary = [
        {"column": index, "name": page.columns[index], "minimum": str(low), "maximum": str(high)}
        for index, (low, high) in measures.items()
    ]
    reply = await provider.complete(
        ModelTask(
            task_name="result_interpretation",
            input_text=json.dumps({"question": question, "numeric_summaries": summary}),
            evidence=EvidenceBundle("result-statistics", "local", ()),
            output_contract=(
                "Select one listed column index and observation (range, maximum, or minimum) "
                "that is most relevant to the question. Do not generate any factual claims."
            ),
            output_type=ObservationChoice,
        )
    )
    chosen = ObservationChoice.model_validate_json(reply.content)
    if chosen.column not in measures:
        raise ValueError("The model selected a column outside the verified result summary.")
    low, high = measures[chosen.column]
    name = page.columns[chosen.column]
    if chosen.observation == "range":
        return f"{name} ranged from {low} to {high} across the returned rows."
    value = high if chosen.observation == "maximum" else low
    return f"The {chosen.observation} {name} among the returned rows was {value}."
