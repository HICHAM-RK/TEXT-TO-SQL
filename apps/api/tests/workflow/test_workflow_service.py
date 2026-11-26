"""User-visible workflow orchestration behavior tests."""

from datetime import UTC, datetime

import pytest

from text_to_sql_api.application.contracts import ModelResponse, ModelTask, ModelUsage
from text_to_sql_api.domain import QuerySessionState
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
