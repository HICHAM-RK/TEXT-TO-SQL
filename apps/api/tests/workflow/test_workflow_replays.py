"""Recorded, deterministic workflow replays that never contact a model provider."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from text_to_sql_api.adapters.strands_bedrock import ModelProviderError
from text_to_sql_api.application.contracts import (
    IndexRecord,
    ModelResponse,
    ModelTask,
    ModelUsage,
    RetrievalQuery,
)
from text_to_sql_api.domain import DataCatalog, EvidenceBundle, QueryPlan, SQLCandidate
from text_to_sql_api.domain.authorization import ValidationReport
from text_to_sql_api.workflow.service import WorkflowService

_CASES = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "workflow_replays.json").read_text(encoding="utf-8")
)


class _RecordedProvider:
    def __init__(self, case: dict[str, Any]) -> None:
        self._case = case

    async def complete(self, task: ModelTask) -> ModelResponse:
        del task
        if self._case.get("provider_error"):
            raise ModelProviderError("Model provider request failed")
        return ModelResponse(
            content=json.dumps(self._case["response"], sort_keys=True),
            usage=ModelUsage(input_tokens=10, output_tokens=10),
        )


class _UnusedRetrievalStore:
    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        del records

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        raise AssertionError(f"Unexpected retrieval for {query.workspace_id}")

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        del workspace_id, owner_id, version


class _UnusedValidator:
    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport:
        del candidate, plan, catalog
        raise AssertionError("Unexpected validation during an Understand replay")


def _service(case: dict[str, Any]) -> WorkflowService:
    return WorkflowService(
        model_provider=_RecordedProvider(case),
        retrieval_store=_UnusedRetrievalStore(),
        candidate_validator=_UnusedValidator(),
        session_id_factory=lambda: f"replay-{case['case_id']}",
        clock=lambda: datetime(2026, 11, 26, 18, 0, tzinfo=UTC),
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "case",
    [case for case in _CASES if not case.get("provider_error")],
    ids=lambda case: str(case["case_id"]),
)
async def test_recorded_understanding_outcomes(case: dict[str, Any]) -> None:
    snapshot = await _service(case).start(
        workspace_id="workspace-replay",
        question=str(case["question"]),
    )

    assert snapshot.session.state.value == case["expected_state"]
    assert snapshot.candidate is None
    assert snapshot.session.approval is None


@pytest.mark.anyio
async def test_recorded_provider_failure_is_sanitized() -> None:
    case = next(item for item in _CASES if item.get("provider_error"))

    with pytest.raises(ModelProviderError, match=str(case["expected_error"])):
        await _service(case).start(
            workspace_id="workspace-replay",
            question=str(case["question"]),
        )
