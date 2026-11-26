"""Fixed typed workflow orchestration independent of Strands and providers."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime

from text_to_sql_api.application.contracts import ModelTask
from text_to_sql_api.application.ports import ModelProvider
from text_to_sql_api.domain import EvidenceBundle, QuerySession, QuerySessionState
from text_to_sql_api.workflow.contracts import (
    ClarificationExchange,
    WorkflowEvent,
    WorkflowEventStatus,
    WorkflowSnapshot,
    WorkflowStage,
)
from text_to_sql_api.workflow.understanding import (
    UnderstandingDecision,
    UnderstandingOutput,
    parse_understanding_output,
)


class WorkflowService:
    """Advance only through the repository's fixed workflow stages."""

    def __init__(
        self,
        *,
        model_provider: ModelProvider,
        session_id_factory: Callable[[], str],
        clock: Callable[[], datetime],
        max_clarifications: int = 2,
    ) -> None:
        if max_clarifications <= 0:
            raise ValueError("Maximum clarifications must be positive")
        self._model_provider = model_provider
        self._session_id_factory = session_id_factory
        self._clock = clock
        self._max_clarifications = max_clarifications
        self._snapshots: dict[str, WorkflowSnapshot] = {}

    async def start(self, *, workspace_id: str, question: str) -> WorkflowSnapshot:
        """Interpret one question and pause when material ambiguity remains."""

        if not workspace_id.strip() or not question.strip():
            raise ValueError("Workspace and question must not be empty")
        session_id = self._session_id_factory()
        if not session_id or session_id in self._snapshots:
            raise ValueError("Generated Query Session identifier is invalid or already exists")
        session = QuerySession.create(
            session_id=session_id,
            workspace_id=workspace_id,
        ).transition_to(QuerySessionState.UNDERSTANDING)
        events: tuple[WorkflowEvent, ...] = (
            self._event(
                session_id=session_id,
                sequence=1,
                status=WorkflowEventStatus.STARTED,
                message="Understanding the business question",
            ),
        )
        empty_evidence = EvidenceBundle(
            bundle_id=f"{session_id}-understanding-context",
            workspace_id=workspace_id,
            references=(),
        )
        response = await self._model_provider.complete(
            ModelTask(
                task_name="understand_question",
                input_text=question,
                evidence=empty_evidence,
                output_contract=json.dumps(UnderstandingOutput.model_json_schema(), sort_keys=True),
            )
        )
        output = parse_understanding_output(response.content)
        next_state, event_status, event_message = _outcome_transition(output.decision)
        session = session.transition_to(next_state)
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=2,
                status=event_status,
                message=event_message,
            ),
        )
        snapshot = WorkflowSnapshot(
            question=question,
            session=session,
            intent=output.intent.to_domain() if output.intent is not None else None,
            clarification_question=output.clarification_question,
            clarifications=(),
            abstention_reason=output.abstention_reason,
            candidate=None,
            events=events,
        )
        self._snapshots[session_id] = snapshot
        return snapshot

    async def resume_with_clarification(
        self,
        *,
        session_id: str,
        workspace_id: str,
        answer: str,
    ) -> WorkflowSnapshot:
        """Record one answer and repeat Understand without rewriting prior events."""

        snapshot = self._snapshots.get(session_id)
        if snapshot is None or snapshot.session.workspace_id != workspace_id:
            raise LookupError("Query Session was not found in this workspace")
        if snapshot.session.state is not QuerySessionState.NEEDS_CLARIFICATION:
            raise ValueError("Query Session is not awaiting clarification")
        if not answer.strip() or snapshot.clarification_question is None:
            raise ValueError("A non-empty clarification answer is required")

        exchange = ClarificationExchange(
            question=snapshot.clarification_question,
            answer=answer,
        )
        clarifications = (*snapshot.clarifications, exchange)
        session = snapshot.session.transition_to(QuerySessionState.UNDERSTANDING)
        events = (
            *snapshot.events,
            self._event(
                session_id=session_id,
                sequence=len(snapshot.events) + 1,
                status=WorkflowEventStatus.STARTED,
                message="Revisiting the question with the recorded clarification",
            ),
        )
        input_text = json.dumps(
            {
                "question": snapshot.question,
                "clarifications": [
                    {"question": item.question, "answer": item.answer} for item in clarifications
                ],
            },
            sort_keys=True,
        )
        response = await self._model_provider.complete(
            ModelTask(
                task_name="understand_question",
                input_text=input_text,
                evidence=EvidenceBundle(
                    bundle_id=f"{session_id}-understanding-context-{len(clarifications) + 1}",
                    workspace_id=workspace_id,
                    references=(),
                ),
                output_contract=json.dumps(UnderstandingOutput.model_json_schema(), sort_keys=True),
            )
        )
        output = parse_understanding_output(response.content)
        clarification_question = output.clarification_question
        abstention_reason = output.abstention_reason
        if (
            output.decision is UnderstandingDecision.CLARIFY
            and len(clarifications) >= self._max_clarifications
        ):
            next_state = QuerySessionState.ABSTAINED
            event_status = WorkflowEventStatus.ABSTAINED
            event_message = "Clarification limit reached without a grounded interpretation"
            clarification_question = None
            abstention_reason = (
                "The question remains ambiguous after the allowed clarification attempts."
            )
        else:
            next_state, event_status, event_message = _outcome_transition(output.decision)
        session = session.transition_to(next_state)
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                status=event_status,
                message=event_message,
            ),
        )
        resumed = WorkflowSnapshot(
            question=snapshot.question,
            session=session,
            intent=output.intent.to_domain() if output.intent is not None else None,
            clarification_question=clarification_question,
            clarifications=clarifications,
            abstention_reason=abstention_reason,
            candidate=None,
            events=events,
        )
        self._snapshots[session_id] = resumed
        return resumed

    def _event(
        self,
        *,
        session_id: str,
        sequence: int,
        status: WorkflowEventStatus,
        message: str,
    ) -> WorkflowEvent:
        return WorkflowEvent(
            event_id=f"{session_id}-event-{sequence}",
            session_id=session_id,
            stage=WorkflowStage.UNDERSTAND,
            status=status,
            message=message,
            artifact_references=(),
            occurred_at=self._clock(),
        )


def _outcome_transition(
    decision: UnderstandingDecision,
) -> tuple[QuerySessionState, WorkflowEventStatus, str]:
    return {
        UnderstandingDecision.ANSWERABLE: (
            QuerySessionState.RETRIEVING,
            WorkflowEventStatus.COMPLETED,
            "Business question understood",
        ),
        UnderstandingDecision.CLARIFY: (
            QuerySessionState.NEEDS_CLARIFICATION,
            WorkflowEventStatus.PAUSED,
            "Clarification is required before retrieval",
        ),
        UnderstandingDecision.ABSTAIN: (
            QuerySessionState.ABSTAINED,
            WorkflowEventStatus.ABSTAINED,
            "The question cannot be answered from approved data",
        ),
    }[decision]
