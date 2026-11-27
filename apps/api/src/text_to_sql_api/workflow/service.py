"""Fixed typed workflow orchestration independent of Strands and providers."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime

from text_to_sql_api.application.contracts import ModelTask, RetrievalQuery
from text_to_sql_api.application.ports import CandidateValidator, ModelProvider, RetrievalStore
from text_to_sql_api.domain import (
    DataCatalog,
    EvidenceBundle,
    QueryPlan,
    QuerySession,
    QuerySessionState,
    SQLCandidate,
    SQLCandidateAuthor,
    validate_query_plan,
)
from text_to_sql_api.workflow.contracts import (
    ClarificationExchange,
    WorkflowEvent,
    WorkflowEventStatus,
    WorkflowExplanation,
    WorkflowSnapshot,
    WorkflowStage,
)
from text_to_sql_api.workflow.explanation import (
    ExplanationOutput,
    parse_explanation_output,
)
from text_to_sql_api.workflow.generation import (
    SQLGenerationOutput,
    parse_sql_generation_output,
)
from text_to_sql_api.workflow.planning import (
    PlanningOutput,
    parse_planning_output,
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
        retrieval_store: RetrievalStore,
        candidate_validator: CandidateValidator,
        session_id_factory: Callable[[], str],
        clock: Callable[[], datetime],
        max_clarifications: int = 2,
    ) -> None:
        if max_clarifications <= 0:
            raise ValueError("Maximum clarifications must be positive")
        self._model_provider = model_provider
        self._retrieval_store = retrieval_store
        self._candidate_validator = candidate_validator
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
                output_type=UnderstandingOutput,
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
            evidence=None,
            plan=None,
            candidate=None,
            validation=None,
            explanation=None,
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
                output_type=UnderstandingOutput,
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
            evidence=snapshot.evidence,
            plan=snapshot.plan,
            candidate=None,
            validation=None,
            explanation=None,
            events=events,
        )
        self._snapshots[session_id] = resumed
        return resumed

    async def retrieve_and_plan(
        self,
        *,
        session_id: str,
        workspace_id: str,
        catalog: DataCatalog,
    ) -> WorkflowSnapshot:
        """Retrieve workspace evidence and validate a structural Query Plan."""

        snapshot = self._snapshots.get(session_id)
        if snapshot is None or snapshot.session.workspace_id != workspace_id:
            raise LookupError("Query Session was not found in this workspace")
        if snapshot.session.state is not QuerySessionState.RETRIEVING or snapshot.intent is None:
            raise ValueError("Query Session is not ready for retrieval")

        events = (
            *snapshot.events,
            self._event(
                session_id=session_id,
                sequence=len(snapshot.events) + 1,
                stage=WorkflowStage.RETRIEVE,
                status=WorkflowEventStatus.STARTED,
                message="Retrieving approved evidence",
            ),
        )
        evidence = await self._retrieval_store.search(
            RetrievalQuery(
                workspace_id=workspace_id,
                text=snapshot.question,
                limit=10,
            )
        )
        if evidence.workspace_id != workspace_id:
            raise ValueError("Retrieval returned evidence from another workspace")
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.RETRIEVE,
                status=WorkflowEventStatus.COMPLETED,
                message="Approved evidence retrieved",
            ),
        )
        session = snapshot.session.transition_to(QuerySessionState.PLANNING)
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.PLAN,
                status=WorkflowEventStatus.STARTED,
                message="Building a catalog-grounded Query Plan",
            ),
        )
        response = await self._model_provider.complete(
            ModelTask(
                task_name="plan_query",
                input_text=json.dumps(
                    {
                        "question": snapshot.question,
                        "intent": asdict(snapshot.intent),
                        "source_id": catalog.source_id,
                        "catalog_version": catalog.version,
                    },
                    sort_keys=True,
                ),
                evidence=evidence,
                output_contract=json.dumps(PlanningOutput.model_json_schema(), sort_keys=True),
                output_type=PlanningOutput,
            )
        )
        output = parse_planning_output(response.content)
        plan = validate_query_plan(
            QueryPlan(
                plan_id=f"{session_id}-plan-1",
                source_id=catalog.source_id,
                catalog_version=catalog.version,
                relation_names=output.relation_names,
                relationship_ids=output.relationship_ids,
                selected_fields=output.selected_fields,
                unresolved_assumptions=(),
            ),
            catalog,
        )
        if output.unresolved_assumptions:
            session = session.transition_to(QuerySessionState.NEEDS_CLARIFICATION)
            events = (
                *events,
                self._event(
                    session_id=session_id,
                    sequence=len(events) + 1,
                    stage=WorkflowStage.PLAN,
                    status=WorkflowEventStatus.PAUSED,
                    message="Query Plan requires clarification before SQL generation",
                ),
            )
            paused = WorkflowSnapshot(
                question=snapshot.question,
                session=session,
                intent=snapshot.intent,
                clarification_question=output.clarification_question,
                clarifications=snapshot.clarifications,
                abstention_reason=None,
                evidence=evidence,
                plan=None,
                candidate=None,
                validation=None,
                explanation=None,
                events=events,
            )
            self._snapshots[session_id] = paused
            return paused
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.PLAN,
                status=WorkflowEventStatus.COMPLETED,
                message="Query Plan grounded in the active catalog",
            ),
        )
        planned = WorkflowSnapshot(
            question=snapshot.question,
            session=session,
            intent=snapshot.intent,
            clarification_question=None,
            clarifications=snapshot.clarifications,
            abstention_reason=None,
            evidence=evidence,
            plan=plan,
            candidate=None,
            validation=None,
            explanation=None,
            events=events,
        )
        self._snapshots[session_id] = planned
        return planned

    async def generate_sql_candidate(
        self,
        *,
        session_id: str,
        workspace_id: str,
        dialect: str,
        semantic_version: str,
        policy_version: str,
    ) -> WorkflowSnapshot:
        """Generate one immutable candidate that remains pending deterministic validation."""

        snapshot = self._snapshots.get(session_id)
        if snapshot is None or snapshot.session.workspace_id != workspace_id:
            raise LookupError("Query Session was not found in this workspace")
        if (
            snapshot.session.state is not QuerySessionState.PLANNING
            or snapshot.intent is None
            or snapshot.evidence is None
            or snapshot.plan is None
        ):
            raise ValueError("Query Session is not ready for SQL generation")
        if not dialect.strip() or not semantic_version.strip() or not policy_version.strip():
            raise ValueError("SQL binding versions and dialect must not be empty")

        events = (
            *snapshot.events,
            self._event(
                session_id=session_id,
                sequence=len(snapshot.events) + 1,
                stage=WorkflowStage.PLAN,
                status=WorkflowEventStatus.STARTED,
                message="Generating a reviewable SQL candidate",
                artifact_references=(snapshot.plan.plan_id, snapshot.evidence.bundle_id),
            ),
        )
        response = await self._model_provider.complete(
            ModelTask(
                task_name="generate_sql",
                input_text=json.dumps(
                    {
                        "question": snapshot.question,
                        "intent": asdict(snapshot.intent),
                        "query_plan": asdict(snapshot.plan),
                        "dialect": dialect,
                    },
                    sort_keys=True,
                ),
                evidence=snapshot.evidence,
                output_contract=json.dumps(
                    SQLGenerationOutput.model_json_schema(),
                    sort_keys=True,
                ),
                output_type=SQLGenerationOutput,
            )
        )
        output = parse_sql_generation_output(response.content)
        candidate = SQLCandidate.create(
            candidate_id=f"{session_id}-candidate-{snapshot.session.candidate_revision + 1}",
            sql=output.sql,
            dialect=dialect,
            source_id=snapshot.plan.source_id,
            catalog_version=snapshot.plan.catalog_version,
            semantic_version=semantic_version,
            policy_version=policy_version,
            evidence_bundle_id=snapshot.evidence.bundle_id,
            query_plan_id=snapshot.plan.plan_id,
            author=SQLCandidateAuthor.AGENT,
        )
        session = snapshot.session.prepare_candidate(candidate)
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.PLAN,
                status=WorkflowEventStatus.COMPLETED,
                message="SQL candidate ready for deterministic validation",
                artifact_references=(candidate.candidate_id,),
            ),
        )
        generated = WorkflowSnapshot(
            question=snapshot.question,
            session=session,
            intent=snapshot.intent,
            clarification_question=None,
            clarifications=snapshot.clarifications,
            abstention_reason=None,
            evidence=snapshot.evidence,
            plan=snapshot.plan,
            candidate=candidate,
            validation=None,
            explanation=None,
            events=events,
        )
        self._snapshots[session_id] = generated
        return generated

    async def validate_and_explain(
        self,
        *,
        session_id: str,
        workspace_id: str,
        catalog: DataCatalog,
    ) -> WorkflowSnapshot:
        """Validate deterministically, explain safely, and stop before approval."""

        snapshot = self._snapshots.get(session_id)
        if snapshot is None or snapshot.session.workspace_id != workspace_id:
            raise LookupError("Query Session was not found in this workspace")
        if (
            snapshot.session.state is not QuerySessionState.VALIDATING
            or snapshot.intent is None
            or snapshot.evidence is None
            or snapshot.plan is None
            or snapshot.candidate is None
        ):
            raise ValueError("Query Session is not ready for deterministic validation")

        events = (
            *snapshot.events,
            self._event(
                session_id=session_id,
                sequence=len(snapshot.events) + 1,
                stage=WorkflowStage.VALIDATE,
                status=WorkflowEventStatus.STARTED,
                message="Running deterministic SQL safety checks",
                artifact_references=(snapshot.candidate.candidate_id,),
            ),
        )
        validation = await self._candidate_validator.validate(
            snapshot.candidate,
            snapshot.plan,
            catalog,
        )
        session = snapshot.session.record_validation(validation)
        if session.state is not QuerySessionState.AWAITING_APPROVAL:
            status = (
                WorkflowEventStatus.PAUSED
                if session.state is QuerySessionState.NEEDS_CLARIFICATION
                else WorkflowEventStatus.FAILED
            )
            events = (
                *events,
                self._event(
                    session_id=session_id,
                    sequence=len(events) + 1,
                    stage=WorkflowStage.VALIDATE,
                    status=status,
                    message="SQL candidate did not pass deterministic validation",
                    artifact_references=(snapshot.candidate.candidate_id,),
                ),
            )
            blocked = WorkflowSnapshot(
                question=snapshot.question,
                session=session,
                intent=snapshot.intent,
                clarification_question=None,
                clarifications=snapshot.clarifications,
                abstention_reason=None,
                evidence=snapshot.evidence,
                plan=snapshot.plan,
                candidate=snapshot.candidate,
                validation=validation,
                explanation=None,
                events=events,
            )
            self._snapshots[session_id] = blocked
            return blocked

        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.VALIDATE,
                status=WorkflowEventStatus.COMPLETED,
                message="SQL candidate passed deterministic validation",
                artifact_references=(snapshot.candidate.candidate_id,),
            ),
            self._event(
                session_id=session_id,
                sequence=len(events) + 2,
                stage=WorkflowStage.EXPLAIN,
                status=WorkflowEventStatus.STARTED,
                message="Preparing a user-safe explanation",
                artifact_references=(snapshot.candidate.candidate_id,),
            ),
        )
        response = await self._model_provider.complete(
            ModelTask(
                task_name="explain_candidate",
                input_text=json.dumps(
                    {
                        "question": snapshot.question,
                        "intent": asdict(snapshot.intent),
                        "query_plan": asdict(snapshot.plan),
                        "sql": snapshot.candidate.sql,
                        "validation_checks": validation.checks,
                        "validation_warnings": validation.warnings,
                    },
                    sort_keys=True,
                ),
                evidence=snapshot.evidence,
                output_contract=json.dumps(
                    ExplanationOutput.model_json_schema(),
                    sort_keys=True,
                ),
                output_type=ExplanationOutput,
            )
        )
        output = parse_explanation_output(response.content)
        explanation = WorkflowExplanation(
            summary=output.summary,
            assumptions=output.assumptions,
            validation_summary=output.validation_summary,
        )
        events = (
            *events,
            self._event(
                session_id=session_id,
                sequence=len(events) + 1,
                stage=WorkflowStage.EXPLAIN,
                status=WorkflowEventStatus.COMPLETED,
                message="Review explanation prepared",
                artifact_references=(snapshot.candidate.candidate_id,),
            ),
            self._event(
                session_id=session_id,
                sequence=len(events) + 2,
                stage=WorkflowStage.AWAIT_APPROVAL,
                status=WorkflowEventStatus.COMPLETED,
                message="Waiting for explicit user approval",
                artifact_references=(snapshot.candidate.candidate_id,),
            ),
        )
        explained = WorkflowSnapshot(
            question=snapshot.question,
            session=session,
            intent=snapshot.intent,
            clarification_question=None,
            clarifications=snapshot.clarifications,
            abstention_reason=None,
            evidence=snapshot.evidence,
            plan=snapshot.plan,
            candidate=snapshot.candidate,
            validation=validation,
            explanation=explanation,
            events=events,
        )
        self._snapshots[session_id] = explained
        return explained

    def _event(
        self,
        *,
        session_id: str,
        sequence: int,
        stage: WorkflowStage = WorkflowStage.UNDERSTAND,
        status: WorkflowEventStatus,
        message: str,
        artifact_references: tuple[str, ...] = (),
    ) -> WorkflowEvent:
        return WorkflowEvent(
            event_id=f"{session_id}-event-{sequence}",
            session_id=session_id,
            stage=stage,
            status=status,
            message=message,
            artifact_references=artifact_references,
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
