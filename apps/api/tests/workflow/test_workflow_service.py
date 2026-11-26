"""User-visible workflow orchestration behavior tests."""

from datetime import UTC, datetime

import pytest

from text_to_sql_api.application.contracts import (
    IndexRecord,
    ModelResponse,
    ModelTask,
    ModelUsage,
    RetrievalQuery,
)
from text_to_sql_api.domain import (
    CatalogField,
    CatalogMismatchError,
    CatalogRelation,
    DataCatalog,
    EvidenceBundle,
    EvidenceKind,
    EvidenceReference,
    QueryPlan,
    QuerySessionState,
    SQLCandidate,
    ValidationReport,
)
from text_to_sql_api.workflow.explanation import ExplanationOutputError
from text_to_sql_api.workflow.service import WorkflowService
from text_to_sql_api.workflow.understanding import UnderstandingOutputError


class _ModelProviderFake:
    def __init__(self, response_content: str | list[str]) -> None:
        self._responses = (
            [response_content] if isinstance(response_content, str) else list(response_content)
        )
        self.tasks: list[ModelTask] = []

    async def complete(self, task: ModelTask) -> ModelResponse:
        self.tasks.append(task)
        return ModelResponse(
            content=self._responses.pop(0),
            usage=ModelUsage(input_tokens=18, output_tokens=24),
            provider_request_id="provider-request-1",
        )


class _RetrievalStoreFake:
    def __init__(self, bundle: EvidenceBundle | None = None) -> None:
        self.bundle = bundle
        self.queries: list[RetrievalQuery] = []

    async def upsert(self, records: tuple[IndexRecord, ...]) -> None:
        del records

    async def search(self, query: RetrievalQuery) -> EvidenceBundle:
        self.queries.append(query)
        return self.bundle or EvidenceBundle(
            bundle_id="empty-evidence",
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


class _CandidateValidatorFake:
    def __init__(self, *, passes: bool = True) -> None:
        self._passes = passes
        self.calls: list[tuple[SQLCandidate, QueryPlan, DataCatalog]] = []

    async def validate(
        self,
        candidate: SQLCandidate,
        plan: QueryPlan,
        catalog: DataCatalog,
    ) -> ValidationReport:
        self.calls.append((candidate, plan, catalog))
        if self._passes:
            return ValidationReport.passed_for(candidate, checks=("deterministic-fixture",))
        return ValidationReport.rejected_for(candidate, checks=("deterministic-fixture",))


@pytest.mark.anyio
async def test_ambiguous_question_pauses_with_one_focused_clarification() -> None:
    provider = _ModelProviderFake(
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
  "clarification_question": "Should revenue mean gross revenue or net revenue?",
  "abstention_reason": null
}"""
    )
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(),
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: "session-1",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )

    snapshot = await service.start(
        workspace_id="workspace-1",
        question="Show revenue by month",
    )

    assert snapshot.session.state is QuerySessionState.NEEDS_CLARIFICATION
    assert snapshot.intent is not None
    assert snapshot.intent.unresolved_terms == ("revenue",)
    assert snapshot.clarification_question == ("Should revenue mean gross revenue or net revenue?")
    assert snapshot.abstention_reason is None
    assert snapshot.candidate is None
    assert [event.status.value for event in snapshot.events] == ["started", "paused"]
    assert all(event.message for event in snapshot.events)
    assert all(not hasattr(event, "reasoning") for event in snapshot.events)
    assert len(provider.tasks) == 1
    assert provider.tasks[0].task_name == "understand_question"
    assert provider.tasks[0].evidence.references == ()


@pytest.mark.anyio
async def test_answerable_question_advances_to_retrieval_without_sql() -> None:
    provider = _ModelProviderFake(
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
}"""
    )
    service = _service(provider, session_id="session-answerable")

    snapshot = await service.start(
        workspace_id="workspace-1",
        question="What is net revenue by region?",
    )

    assert snapshot.session.state is QuerySessionState.RETRIEVING
    assert snapshot.intent is not None
    assert snapshot.intent.metrics == ("net_revenue",)
    assert snapshot.clarification_question is None
    assert snapshot.abstention_reason is None
    assert snapshot.candidate is None
    assert [event.status.value for event in snapshot.events] == ["started", "completed"]


@pytest.mark.anyio
async def test_impossible_question_abstains_with_displayable_reason_and_no_sql() -> None:
    provider = _ModelProviderFake(
        """{
  "decision": "abstain",
  "intent": null,
  "clarification_question": null,
  "abstention_reason": "The approved source does not contain employee salary data."
}"""
    )
    service = _service(provider, session_id="session-abstained")

    snapshot = await service.start(
        workspace_id="workspace-1",
        question="Show employee salaries",
    )

    assert snapshot.session.state is QuerySessionState.ABSTAINED
    assert snapshot.intent is None
    assert snapshot.abstention_reason == (
        "The approved source does not contain employee salary data."
    )
    assert snapshot.candidate is None
    assert snapshot.events[-1].status.value == "abstained"


@pytest.mark.anyio
async def test_hidden_reasoning_or_malformed_output_fails_closed() -> None:
    provider = _ModelProviderFake(
        """{
  "decision": "abstain",
  "intent": null,
  "clarification_question": null,
  "abstention_reason": "Unsupported request.",
  "reasoning": "private chain of thought"
}"""
    )
    service = _service(provider, session_id="session-invalid")

    with pytest.raises(UnderstandingOutputError, match="invalid Understand result"):
        await service.start(workspace_id="workspace-1", question="Unsupported request")


def _service(provider: _ModelProviderFake, *, session_id: str) -> WorkflowService:
    return WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(),
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: session_id,
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )


@pytest.mark.anyio
async def test_clarification_answer_resumes_understanding_and_preserves_exchange() -> None:
    clarify = """{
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
    resolved = """{
  "decision": "answerable",
  "intent": {
    "entities": ["sale"],
    "metrics": ["net_revenue"],
    "dimensions": [],
    "filters": [],
    "time_scope": null,
    "expected_grain": null,
    "output_shape": "table",
    "unresolved_terms": []
  },
  "clarification_question": null,
  "abstention_reason": null
}"""
    provider = _ModelProviderFake([clarify, resolved])
    service = _service(provider, session_id="session-resumed")
    paused = await service.start(workspace_id="workspace-1", question="Show revenue")

    resumed = await service.resume_with_clarification(
        session_id=paused.session.session_id,
        workspace_id="workspace-1",
        answer="Use net revenue.",
    )

    assert resumed.session.state is QuerySessionState.RETRIEVING
    assert resumed.intent is not None
    assert resumed.intent.metrics == ("net_revenue",)
    assert [(item.question, item.answer) for item in resumed.clarifications] == [
        ("Should revenue mean gross or net revenue?", "Use net revenue.")
    ]
    assert [event.status.value for event in resumed.events] == [
        "started",
        "paused",
        "started",
        "completed",
    ]
    assert len(provider.tasks) == 2
    assert "Use net revenue." in provider.tasks[1].input_text
    assert resumed.candidate is None


@pytest.mark.anyio
async def test_clarification_limit_abstains_instead_of_looping_or_guessing() -> None:
    clarification = """{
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
  "clarification_question": "Can you define revenue more precisely?",
  "abstention_reason": null
}"""
    provider = _ModelProviderFake([clarification, clarification])
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(),
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: "session-loop-bounded",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
        max_clarifications=1,
    )
    paused = await service.start(workspace_id="workspace-1", question="Show revenue")

    stopped = await service.resume_with_clarification(
        session_id=paused.session.session_id,
        workspace_id="workspace-1",
        answer="Use the usual definition.",
    )

    assert stopped.session.state is QuerySessionState.ABSTAINED
    assert stopped.clarification_question is None
    assert stopped.abstention_reason == (
        "The question remains ambiguous after the allowed clarification attempts."
    )
    assert stopped.events[-1].status.value == "abstained"
    assert stopped.candidate is None


@pytest.mark.anyio
async def test_retrieves_workspace_evidence_and_builds_a_catalog_grounded_plan() -> None:
    understanding = """{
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
}"""
    planning = """{
  "relation_names": ["uploaded_data"],
  "relationship_ids": [],
  "selected_fields": ["uploaded_data.region", "uploaded_data.net_revenue"],
  "unresolved_assumptions": []
}"""
    provider = _ModelProviderFake([understanding, planning])
    evidence = EvidenceBundle(
        bundle_id="bundle-plan-1",
        workspace_id="workspace-1",
        references=(
            EvidenceReference(
                reference_id="metric-net-revenue",
                kind=EvidenceKind.SEMANTIC_DEFINITION,
                owner_id="demo-semantics",
                version="semantic-v1",
                excerpt="net revenue uses uploaded_data.net_revenue",
                retrieval_reason="Hybrid semantic match",
                relevance_score=0.95,
            ),
        ),
    )
    retrieval = _RetrievalStoreFake(evidence)
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=retrieval,
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: "session-planned",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )
    started = await service.start(
        workspace_id="workspace-1",
        question="What is net revenue by region?",
    )

    planned = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )

    assert planned.session.state is QuerySessionState.PLANNING
    assert planned.evidence == evidence
    assert planned.plan is not None
    assert planned.plan.source_id == "source-1"
    assert planned.plan.catalog_version == "catalog-v1"
    assert planned.plan.relation_names == ("uploaded_data",)
    assert planned.plan.selected_fields == (
        "uploaded_data.region",
        "uploaded_data.net_revenue",
    )
    assert planned.candidate is None
    assert retrieval.queries == [
        RetrievalQuery(
            workspace_id="workspace-1",
            text="What is net revenue by region?",
            limit=10,
        )
    ]
    assert provider.tasks[1].task_name == "plan_query"
    assert provider.tasks[1].evidence == evidence
    assert [event.stage.value for event in planned.events[-4:]] == [
        "retrieve",
        "retrieve",
        "plan",
        "plan",
    ]


def _catalog() -> DataCatalog:
    return DataCatalog(
        source_id="source-1",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="uploaded_data",
                fields=(
                    CatalogField(name="region", data_type="VARCHAR", is_nullable=True),
                    CatalogField(name="net_revenue", data_type="DOUBLE", is_nullable=True),
                ),
                primary_key=(),
            ),
        ),
        relationships=(),
        sensitive_fields=frozenset(),
    )


@pytest.mark.anyio
async def test_unknown_plan_objects_are_rejected_before_candidate_generation() -> None:
    provider = _ModelProviderFake(
        [
            _answerable_understanding_json(),
            """{
  "relation_names": ["payroll"],
  "relationship_ids": [],
  "selected_fields": ["payroll.salary"],
  "unresolved_assumptions": []
}""",
        ]
    )
    service = _service(provider, session_id="session-unknown-plan")
    started = await service.start(workspace_id="workspace-1", question="Revenue by region")

    with pytest.raises(CatalogMismatchError, match="Unknown relations.*payroll"):
        await service.retrieve_and_plan(
            session_id=started.session.session_id,
            workspace_id="workspace-1",
            catalog=_catalog(),
        )


@pytest.mark.anyio
async def test_unresolved_plan_assumption_pauses_before_sql_generation() -> None:
    provider = _ModelProviderFake(
        [
            _answerable_understanding_json(),
            """{
  "relation_names": ["uploaded_data"],
  "relationship_ids": [],
  "selected_fields": ["uploaded_data.region", "uploaded_data.net_revenue"],
  "unresolved_assumptions": ["No time range was provided."],
  "clarification_question": "Which reporting period should be used?"
}""",
        ]
    )
    service = _service(provider, session_id="session-plan-clarification")
    started = await service.start(workspace_id="workspace-1", question="Revenue by region")

    paused = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )

    assert paused.session.state is QuerySessionState.NEEDS_CLARIFICATION
    assert paused.clarification_question == "Which reporting period should be used?"
    assert paused.plan is None
    assert paused.candidate is None
    assert paused.evidence is not None
    assert paused.events[-1].status.value == "paused"


def _answerable_understanding_json() -> str:
    return """{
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
}"""


@pytest.mark.anyio
async def test_generated_sql_candidate_is_immutable_and_bound_to_exact_artifacts() -> None:
    provider = _ModelProviderFake(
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
  "sql": "SELECT region, SUM(net_revenue) AS net_revenue FROM uploaded_data GROUP BY region"
}""",
        ]
    )
    evidence = EvidenceBundle(
        bundle_id="bundle-candidate-1",
        workspace_id="workspace-1",
        references=(
            EvidenceReference(
                reference_id="metric-net-revenue",
                kind=EvidenceKind.SEMANTIC_DEFINITION,
                owner_id="demo-semantics",
                version="semantic-v1",
                excerpt="net revenue uses uploaded_data.net_revenue",
                retrieval_reason="Hybrid semantic match",
                relevance_score=0.95,
            ),
        ),
    )
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(evidence),
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: "session-candidate",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )
    started = await service.start(
        workspace_id="workspace-1",
        question="What is net revenue by region?",
    )
    planned = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )

    generated = await service.generate_sql_candidate(
        session_id=planned.session.session_id,
        workspace_id="workspace-1",
        dialect="duckdb",
        semantic_version="semantic-v1",
        policy_version="read-policy-v1",
    )

    assert generated.session.state is QuerySessionState.VALIDATING
    assert generated.candidate is not None
    assert generated.candidate.sql.startswith("SELECT region")
    assert generated.candidate.dialect == "duckdb"
    assert generated.candidate.binding.source_id == "source-1"
    assert generated.candidate.binding.catalog_version == "catalog-v1"
    assert generated.candidate.binding.semantic_version == "semantic-v1"
    assert generated.candidate.binding.policy_version == "read-policy-v1"
    assert generated.candidate.evidence_bundle_id == evidence.bundle_id
    assert generated.plan is not None
    assert generated.candidate.query_plan_id == generated.plan.plan_id
    assert generated.candidate.author.value == "agent"
    assert generated.session.approval is None
    assert not hasattr(service, "execute")


@pytest.mark.anyio
async def test_rejected_validation_blocks_without_requesting_an_explanation() -> None:
    provider = _ModelProviderFake(
        [
            _answerable_understanding_json(),
            """{
  "relation_names": ["uploaded_data"],
  "relationship_ids": [],
  "selected_fields": ["uploaded_data.region", "uploaded_data.net_revenue"],
  "unresolved_assumptions": []
}""",
            """{
  "sql": "DELETE FROM uploaded_data"
}""",
        ]
    )
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(),
        candidate_validator=_CandidateValidatorFake(passes=False),
        session_id_factory=lambda: "session-rejected",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )
    started = await service.start(workspace_id="workspace-1", question="Revenue by region")
    planned = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )
    generated = await service.generate_sql_candidate(
        session_id=planned.session.session_id,
        workspace_id="workspace-1",
        dialect="duckdb",
        semantic_version="semantic-v1",
        policy_version="read-policy-v1",
    )

    blocked = await service.validate_and_explain(
        session_id=generated.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )

    assert blocked.session.state is QuerySessionState.BLOCKED
    assert blocked.validation is not None
    assert blocked.validation.disposition.value == "rejected"
    assert blocked.explanation is None
    assert blocked.session.approval is None
    assert [task.task_name for task in provider.tasks] == [
        "understand_question",
        "plan_query",
        "generate_sql",
    ]


@pytest.mark.anyio
async def test_explanation_output_rejects_hidden_reasoning_fields() -> None:
    provider = _ModelProviderFake(
        [
            _answerable_understanding_json(),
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
  "summary": "Revenue by region.",
  "assumptions": [],
  "validation_summary": "Passed.",
  "reasoning": "private chain of thought"
}""",
        ]
    )
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(),
        candidate_validator=_CandidateValidatorFake(),
        session_id_factory=lambda: "session-invalid-explanation",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )
    started = await service.start(workspace_id="workspace-1", question="Revenue by region")
    planned = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )
    generated = await service.generate_sql_candidate(
        session_id=planned.session.session_id,
        workspace_id="workspace-1",
        dialect="duckdb",
        semantic_version="semantic-v1",
        policy_version="read-policy-v1",
    )

    with pytest.raises(ExplanationOutputError, match="invalid explanation"):
        await service.validate_and_explain(
            session_id=generated.session.session_id,
            workspace_id="workspace-1",
            catalog=_catalog(),
        )
    assert provider.tasks[2].task_name == "generate_sql"


@pytest.mark.anyio
async def test_passed_deterministic_validation_precedes_explanation_and_approval_wait() -> None:
    provider = _ModelProviderFake(
        [
            _answerable_understanding_json(),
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
  "summary": "This query totals net revenue for each region.",
  "assumptions": [],
  "validation_summary": "The candidate passed deterministic read-only checks."
}""",
        ]
    )
    evidence = EvidenceBundle(
        bundle_id="bundle-validation-1",
        workspace_id="workspace-1",
        references=(
            EvidenceReference(
                reference_id="metric-net-revenue",
                kind=EvidenceKind.SEMANTIC_DEFINITION,
                owner_id="demo-semantics",
                version="semantic-v1",
                excerpt="net revenue uses uploaded_data.net_revenue",
                retrieval_reason="Hybrid semantic match",
                relevance_score=0.95,
            ),
        ),
    )
    validator = _CandidateValidatorFake()
    service = WorkflowService(
        model_provider=provider,
        retrieval_store=_RetrievalStoreFake(evidence),
        candidate_validator=validator,
        session_id_factory=lambda: "session-validation",
        clock=lambda: datetime(2026, 11, 26, 14, 0, tzinfo=UTC),
    )
    started = await service.start(workspace_id="workspace-1", question="Revenue by region")
    planned = await service.retrieve_and_plan(
        session_id=started.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )
    generated = await service.generate_sql_candidate(
        session_id=planned.session.session_id,
        workspace_id="workspace-1",
        dialect="duckdb",
        semantic_version="semantic-v1",
        policy_version="read-policy-v1",
    )

    explained = await service.validate_and_explain(
        session_id=generated.session.session_id,
        workspace_id="workspace-1",
        catalog=_catalog(),
    )

    assert explained.session.state is QuerySessionState.AWAITING_APPROVAL
    assert explained.validation is not None
    assert explained.validation.disposition.value == "passed"
    assert explained.explanation is not None
    assert explained.explanation.summary == "This query totals net revenue for each region."
    assert explained.explanation.assumptions == ()
    assert explained.session.approval is None
    assert len(validator.calls) == 1
    assert provider.tasks[3].task_name == "explain_candidate"
    assert [event.stage.value for event in explained.events[-5:]] == [
        "validate",
        "validate",
        "explain",
        "explain",
        "await_approval",
    ]
    assert not hasattr(service, "execute")
