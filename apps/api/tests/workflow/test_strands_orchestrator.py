"""Safety behavior for the explicit Strands fixed-workflow graph."""

from datetime import UTC, datetime

import pytest

from text_to_sql_api.application.contracts import (
    IndexRecord,
    ModelResponse,
    ModelTask,
    ModelUsage,
    RetrievalQuery,
)
from text_to_sql_api.application.errors import ModelProviderError
from text_to_sql_api.domain import (
    CatalogField,
    CatalogRelation,
    DataCatalog,
    EvidenceBundle,
    QueryPlan,
    QuerySessionState,
    SQLCandidate,
    ValidationReport,
)
from text_to_sql_api.workflow.service import WorkflowService
from text_to_sql_api.workflow.strands_orchestrator import (
    StrandsWorkflowOrchestrator,
    WorkflowOrchestrationError,
    WorkflowResumeRequest,
    WorkflowRunRequest,
)


class _Provider:
    def __init__(self, responses: list[str | Exception]) -> None:
        self._responses = responses

    async def complete(self, task: ModelTask) -> ModelResponse:
        del task
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return ModelResponse(
            content=response,
            usage=ModelUsage(input_tokens=10, output_tokens=10),
        )


class _Retrieval:
    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        del records

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        return EvidenceBundle(
            bundle_id="bundle-orchestrated",
            workspace_id=query.workspace_id,
            references=(),
        )

    async def delete_owner_version(
        self,
        workspace_id: str,
        owner_id: str,
        version: str,
    ) -> None:
        del workspace_id, owner_id, version


class _Validator:
    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport:
        del plan, catalog
        return ValidationReport.passed_for(candidate, checks=("read-only",))


def _catalog() -> DataCatalog:
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="uploaded_data",
                fields=(
                    CatalogField(name="region", data_type="VARCHAR", is_nullable=False),
                    CatalogField(name="net_revenue", data_type="DOUBLE", is_nullable=False),
                ),
                primary_key=(),
            ),
        ),
        relationships=(),
        sensitive_fields=frozenset(),
    )


def _service(responses: list[str | Exception], *, session_id: str) -> WorkflowService:
    return WorkflowService(
        model_provider=_Provider(responses),
        retrieval_store=_Retrieval(),
        candidate_validator=_Validator(),
        session_id_factory=lambda: session_id,
        clock=lambda: datetime(2026, 11, 26, 20, 0, tzinfo=UTC),
    )


@pytest.mark.anyio
async def test_answerable_graph_runs_only_the_fixed_pre_approval_nodes() -> None:
    service = _service(
        [
            """{
  "decision": "answerable",
  "intent": {
    "entities": ["sale"],
    "metrics": ["net_revenue"],
    "dimensions": ["region"],
    "filters": [],
    "time_scope": null,
    "expected_grain": "region",
    "output_shape": "table",
    "unresolved_terms": []
  },
  "clarification_question": null,
  "abstention_reason": null
}""",
            """{
  "relation_names": ["uploaded_data"],
  "relationship_ids": [],
  "selected_fields": ["uploaded_data.region", "uploaded_data.net_revenue"],
  "unresolved_assumptions": []
}""",
            """{
  "sql": "SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region"
}""",
            """{
  "summary": "Totals net revenue for each region.",
  "assumptions": [],
  "validation_summary": "Passed deterministic read-only checks."
}""",
        ],
        session_id="session-orchestrated",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)

    result = await orchestrator.run(
        WorkflowRunRequest(
            workspace_id="workspace-1",
            question="Revenue by region",
            catalog=_catalog(),
            dialect="duckdb",
            semantic_version="semantic-v1",
            policy_version="policy-v1",
        )
    )

    assert result.snapshot.session.state is QuerySessionState.AWAITING_APPROVAL
    assert result.executed_nodes == (
        "understand",
        "retrieve_plan",
        "generate_candidate",
        "validate_explain",
    )
    assert "execute" not in result.graph_nodes
    assert result.snapshot.session.approval is None
    assert not hasattr(service, "execute")


@pytest.mark.anyio
async def test_ambiguous_graph_stops_before_retrieval_and_generation() -> None:
    service = _service(
        [
            """{
  "decision": "clarify",
  "intent": {
    "entities": ["sale"],
    "metrics": ["revenue"],
    "dimensions": [],
    "filters": [],
    "time_scope": null,
    "expected_grain": null,
    "output_shape": "table",
    "unresolved_terms": ["revenue"]
  },
  "clarification_question": "Should revenue mean gross or net revenue?",
  "abstention_reason": null
}"""
        ],
        session_id="session-ambiguous-graph",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)

    result = await orchestrator.run(
        WorkflowRunRequest(
            workspace_id="workspace-1",
            question="Show revenue",
            catalog=_catalog(),
            dialect="duckdb",
            semantic_version="semantic-v1",
            policy_version="policy-v1",
        )
    )

    assert result.snapshot.session.state is QuerySessionState.NEEDS_CLARIFICATION
    assert result.executed_nodes == ("understand",)
    assert result.snapshot.evidence is None
    assert result.snapshot.candidate is None


@pytest.mark.anyio
async def test_clarification_resume_reenters_the_same_fixed_graph() -> None:
    service = _service(
        [
            """{
  "decision": "clarify",
  "intent": {
    "entities": ["sale"],
    "metrics": ["revenue"],
    "dimensions": [],
    "filters": [],
    "time_scope": null,
    "expected_grain": null,
    "output_shape": "table",
    "unresolved_terms": ["revenue"]
  },
  "clarification_question": "Should revenue mean gross or net revenue?",
  "abstention_reason": null
}""",
            """{
  "decision": "answerable",
  "intent": {
    "entities": ["sale"],
    "metrics": ["net_revenue"],
    "dimensions": ["region"],
    "filters": [],
    "time_scope": null,
    "expected_grain": "region",
    "output_shape": "table",
    "unresolved_terms": []
  },
  "clarification_question": null,
  "abstention_reason": null
}""",
            """{
  "relation_names": ["uploaded_data"],
  "relationship_ids": [],
  "selected_fields": ["uploaded_data.region", "uploaded_data.net_revenue"],
  "unresolved_assumptions": []
}""",
            """{
  "sql": "SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region"
}""",
            """{
  "summary": "Totals net revenue for each region.",
  "assumptions": [],
  "validation_summary": "Passed deterministic read-only checks."
}""",
        ],
        session_id="session-resume-graph",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)
    paused = await orchestrator.run(
        WorkflowRunRequest(
            workspace_id="workspace-1",
            question="Show revenue",
            catalog=_catalog(),
            dialect="duckdb",
            semantic_version="semantic-v1",
            policy_version="policy-v1",
        )
    )

    resumed = await orchestrator.resume(
        WorkflowResumeRequest(
            session_id=paused.snapshot.session.session_id,
            workspace_id="workspace-1",
            answer="Use net revenue, grouped by region.",
            catalog=_catalog(),
            dialect="duckdb",
            semantic_version="semantic-v1",
            policy_version="policy-v1",
        )
    )

    assert resumed.snapshot.session.state is QuerySessionState.AWAITING_APPROVAL
    assert resumed.executed_nodes == (
        "understand",
        "retrieve_plan",
        "generate_candidate",
        "validate_explain",
    )
    assert len(resumed.snapshot.clarifications) == 1


@pytest.mark.anyio
async def test_graph_preserves_only_the_sanitized_provider_failure() -> None:
    service = _service(
        [ModelProviderError("Model provider request failed")],
        session_id="session-provider-error-graph",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)

    with pytest.raises(ModelProviderError, match="Model provider request failed"):
        await orchestrator.run(
            WorkflowRunRequest(
                workspace_id="workspace-1",
                question="Show revenue",
                catalog=_catalog(),
                dialect="duckdb",
                semantic_version="semantic-v1",
                policy_version="policy-v1",
            )
        )


@pytest.mark.anyio
async def test_later_provider_failure_cannot_return_a_stale_snapshot() -> None:
    service = _service(
        [
            """{
  "decision": "answerable",
  "intent": {
    "entities": ["sale"],
    "metrics": ["net_revenue"],
    "dimensions": ["region"],
    "filters": [],
    "time_scope": null,
    "expected_grain": "region",
    "output_shape": "table",
    "unresolved_terms": []
  },
  "clarification_question": null,
  "abstention_reason": null
}""",
            ModelProviderError("Model provider request failed"),
        ],
        session_id="session-later-provider-error",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)

    with pytest.raises(ModelProviderError, match="Model provider request failed"):
        await orchestrator.run(
            WorkflowRunRequest(
                workspace_id="workspace-1",
                question="Show revenue",
                catalog=_catalog(),
                dialect="duckdb",
                semantic_version="semantic-v1",
                policy_version="policy-v1",
            )
        )


@pytest.mark.anyio
async def test_unexpected_graph_failure_is_sanitized(
    caplog: pytest.LogCaptureFixture,
) -> None:
    service = _service(
        [RuntimeError("internal secret must not escape")],
        session_id="session-internal-error-graph",
    )
    orchestrator = StrandsWorkflowOrchestrator(service)

    with pytest.raises(WorkflowOrchestrationError, match="Workflow orchestration failed") as error:
        await orchestrator.run(
            WorkflowRunRequest(
                workspace_id="workspace-1",
                question="Show revenue",
                catalog=_catalog(),
                dialect="duckdb",
                semantic_version="semantic-v1",
                policy_version="policy-v1",
            )
        )

    assert "internal secret" not in str(error.value)
    assert "internal secret" not in caplog.text
