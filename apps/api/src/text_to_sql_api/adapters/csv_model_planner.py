"""One optional schema-only model call, followed by catalog resolution and normal validation."""

from dataclasses import replace
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from text_to_sql_api.adapters.http_models import ProviderError
from text_to_sql_api.adapters.studio_sql import manual_artifact
from text_to_sql_api.application.contracts import ModelTask
from text_to_sql_api.application.csv_questions import ClarifyQuestion, ReviewedArtifact
from text_to_sql_api.application.csv_sources import ActiveCsvSource
from text_to_sql_api.application.ports import ModelProvider
from text_to_sql_api.domain import EvidenceBundle, EvidenceKind, EvidenceReference


class AnalysisSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["query", "clarify", "abstain"]
    sql: str = Field(max_length=32000)


def model_schema(source: ActiveCsvSource) -> str:
    """Serialize eligible fields and confirmed relationships without row values."""
    catalog = source.snapshot.catalog
    lines = [
        relation.name
        + "("
        + ", ".join(
            f"{f.name} {f.data_type}"
            for f in relation.fields
            if f"{relation.name}.{f.name}" not in catalog.sensitive_fields
        )
        + ")"
        for relation in catalog.relations
    ]
    lines.extend(
        f"Approved join: {edge.left_relation}.{edge.left_fields[0]} = "
        f"{edge.right_relation}.{edge.right_fields[0]}"
        for edge in catalog.relationships
    )
    schema = "\n".join(lines)
    if len(schema) > 16000:
        raise ClarifyQuestion("The catalog is too large for model assistance. Use SQL Studio.")
    return schema


class CsvModelPlanner:
    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider

    async def __call__(self, question: str, source: ActiveCsvSource) -> ReviewedArtifact | None:
        snapshot = source.snapshot
        catalog = snapshot.catalog
        schema = model_schema(source)
        task = ModelTask(
            task_name="csv_analysis",
            input_text=question,
            evidence=EvidenceBundle(
                bundle_id="csv-schema",
                workspace_id=snapshot.source.workspace_id,
                references=(
                    EvidenceReference(
                        reference_id="catalog",
                        kind=EvidenceKind.CATALOG,
                        owner_id=catalog.source_id,
                        version=catalog.version,
                        excerpt=schema,
                        retrieval_reason="Reviewed fields and confirmed relationships",
                        relevance_score=1.0,
                    ),
                ),
            ),
            output_type=AnalysisSuggestion,
            output_contract=(
                "Return decision query and one read-only DuckDB SELECT when the schema supports "
                "the requested meaning. Use only confirmed joins. Never guess metric definitions, "
                "time periods, field mappings or grain. Return clarify or abstain and empty SQL "
                "when uncertain. Do not include results, commentary or internal reasoning."
            ),
        )
        try:
            response = await self._provider.complete(task)
            suggestion = AnalysisSuggestion.model_validate_json(response.content)
        except ProviderError as error:
            raise ClarifyQuestion(str(error)) from None
        except Exception:
            raise ClarifyQuestion(
                "Model assistance is unavailable. Try a catalog aggregate or SQL Studio."
            ) from None
        if suggestion.decision == "abstain":
            return None
        if suggestion.decision == "clarify":
            raise ClarifyQuestion("Specify the measure, grouping and intended table or join.")
        try:
            artifact = manual_artifact(suggestion.sql, catalog)
        except ValueError:
            raise ClarifyQuestion(
                "The suggestion could not be grounded in the approved schema."
            ) from None
        return replace(artifact, owner_id="model-catalog-query")
