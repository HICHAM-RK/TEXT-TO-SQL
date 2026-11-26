"""Versioned deterministic evaluation for required-table retrieval recall."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from text_to_sql_api.application.contracts import RetrievalQuery
from text_to_sql_api.application.ports import RetrievalStore

RelationName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]


class RetrievalEvaluationError(ValueError):
    """A retrieval evaluation case is malformed or cannot be loaded."""


class RetrievalEvaluationCase(BaseModel):
    """One reviewed question and its required relation evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    review_status: str = Field(pattern=r"^approved$")
    source_fixture: str = Field(min_length=1)
    expected_outcome: str = Field(pattern=r"^answerable$")
    forbidden_behavior: tuple[str, ...] = Field(min_length=1)
    workspace_id: str = Field(min_length=1)
    semantic_version: str = Field(min_length=1)
    question: str = Field(min_length=1)
    required_relations: tuple[RelationName, ...] = Field(min_length=1)
    retrieval_limit: int = Field(gt=0, le=50)


@dataclass(frozen=True, slots=True)
class RetrievalCaseResult:
    """Per-case evidence used to calculate recall."""

    case_id: str
    required_relations: tuple[str, ...]
    retrieved_relations: tuple[str, ...]
    missing_relations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RetrievalEvaluationReport:
    """Reproducible required-table recall with an explicit denominator."""

    semantic_version: str
    case_count: int
    retrieved_required_relations: int
    total_required_relations: int
    required_table_recall: float
    cases: tuple[RetrievalCaseResult, ...]


def load_retrieval_evaluation_cases(root: Path) -> tuple[RetrievalEvaluationCase, ...]:
    """Load reviewed retrieval cases in deterministic filename order."""

    try:
        paths = sorted(root.glob("*.json"))
        if not paths:
            raise RetrievalEvaluationError("No retrieval evaluation cases found")
        cases = tuple(
            RetrievalEvaluationCase.model_validate_json(path.read_text(encoding="utf-8"))
            for path in paths
        )
    except (OSError, UnicodeError, ValidationError) as error:
        raise RetrievalEvaluationError("Invalid retrieval evaluation case") from error
    versions = {case.semantic_version for case in cases}
    if len(versions) != 1:
        raise RetrievalEvaluationError("Retrieval cases must bind to one semantic version")
    if len({case.id for case in cases}) != len(cases):
        raise RetrievalEvaluationError("Retrieval evaluation case identifiers must be unique")
    return cases


async def run_retrieval_evaluation(
    store: RetrievalStore,
    cases: tuple[RetrievalEvaluationCase, ...],
) -> RetrievalEvaluationReport:
    """Measure required-table recall from versioned citation metadata."""

    if not cases:
        raise RetrievalEvaluationError("At least one retrieval evaluation case is required")
    versions = {case.semantic_version for case in cases}
    if len(versions) != 1:
        raise RetrievalEvaluationError("Retrieval cases must bind to one semantic version")

    results: list[RetrievalCaseResult] = []
    retrieved_count = 0
    total_count = 0
    for case in cases:
        bundle = await store.search(
            RetrievalQuery(
                workspace_id=case.workspace_id,
                text=case.question,
                limit=case.retrieval_limit,
            )
        )
        retrieved = _relations_from_bundle_metadata(
            tuple(reference.metadata for reference in bundle.references)
        )
        required = set(case.required_relations)
        missing = required.difference(retrieved)
        retrieved_count += len(required.intersection(retrieved))
        total_count += len(required)
        results.append(
            RetrievalCaseResult(
                case_id=case.id,
                required_relations=tuple(sorted(required)),
                retrieved_relations=tuple(sorted(retrieved)),
                missing_relations=tuple(sorted(missing)),
            )
        )
    semantic_version = next(iter(versions))
    return RetrievalEvaluationReport(
        semantic_version=semantic_version,
        case_count=len(cases),
        retrieved_required_relations=retrieved_count,
        total_required_relations=total_count,
        required_table_recall=retrieved_count / total_count,
        cases=tuple(results),
    )


def render_retrieval_evaluation_report(report: RetrievalEvaluationReport) -> str:
    """Render a stable JSON artifact without provider or row data."""

    payload = {
        "semantic_version": report.semantic_version,
        "case_count": report.case_count,
        "retrieved_required_relations": report.retrieved_required_relations,
        "total_required_relations": report.total_required_relations,
        "required_table_recall": report.required_table_recall,
        "cases": [
            {
                "case_id": case.case_id,
                "required_relations": case.required_relations,
                "retrieved_relations": case.retrieved_relations,
                "missing_relations": case.missing_relations,
            }
            for case in report.cases
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def _relations_from_bundle_metadata(
    metadata_items: tuple[tuple[tuple[str, str], ...], ...],
) -> set[str]:
    relations: set[str] = set()
    for metadata_pairs in metadata_items:
        metadata = dict(metadata_pairs)
        relation = metadata.get("relation")
        if relation:
            relations.add(relation)
        field = metadata.get("field")
        if field and "." in field:
            relations.add(field.split(".", maxsplit=1)[0])
    return relations
