"""Explicit Strands graph for the fixed pre-approval query workflow."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from strands.agent.agent_result import AgentResult
from strands.multiagent import GraphBuilder
from strands.multiagent.base import Status
from strands.multiagent.graph import (
    EdgeConditionWithContext,
    Graph,
    GraphResult,
    GraphState,
)
from strands.telemetry.metrics import EventLoopMetrics

from text_to_sql_api.application.errors import ModelProviderError
from text_to_sql_api.domain import DataCatalog, QuerySessionState
from text_to_sql_api.workflow.contracts import WorkflowSnapshot
from text_to_sql_api.workflow.service import WorkflowService

_CONTEXT_KEY = "text_to_sql_workflow_context"
_GRAPH_NODES = (
    "understand",
    "retrieve_plan",
    "generate_candidate",
    "validate_explain",
)


@dataclass(frozen=True, slots=True)
class WorkflowRunRequest:
    """Inputs required to advance a new question to its next safe pause."""

    workspace_id: str
    question: str
    catalog: DataCatalog
    dialect: str
    semantic_version: str
    policy_version: str


@dataclass(frozen=True, slots=True)
class WorkflowResumeRequest:
    """Inputs required to resume a paused clarification through the same graph."""

    session_id: str
    workspace_id: str
    answer: str
    catalog: DataCatalog
    dialect: str
    semantic_version: str
    policy_version: str


@dataclass(frozen=True, slots=True)
class WorkflowOrchestrationResult:
    """Final authoritative snapshot plus auditable Strands node order."""

    snapshot: WorkflowSnapshot
    executed_nodes: tuple[str, ...]
    graph_nodes: tuple[str, ...]


@dataclass(slots=True)
class _WorkflowContext:
    request: WorkflowRunRequest | WorkflowResumeRequest
    snapshot: WorkflowSnapshot | None = None


class WorkflowOrchestrationError(RuntimeError):
    """Sanitized failure while running the fixed workflow graph."""


class _WorkflowNode:
    """Tool-less deterministic graph node that delegates to WorkflowService."""

    def __init__(
        self,
        action: Callable[[_WorkflowContext], Awaitable[None]],
    ) -> None:
        self._action = action

    async def invoke_async(self, prompt: Any = None, **kwargs: Any) -> AgentResult:
        del prompt
        context = _context_from(kwargs.get("invocation_state"))
        try:
            await self._action(context)
        except ModelProviderError:
            raise
        except Exception:
            raise WorkflowOrchestrationError("Workflow stage failed") from None
        return _node_result()

    def __call__(self, prompt: Any = None, **kwargs: Any) -> AgentResult:
        del prompt, kwargs
        raise RuntimeError("Workflow graph nodes require asynchronous invocation")

    async def stream_async(
        self,
        prompt: Any = None,
        **kwargs: Any,
    ) -> AsyncIterator[dict[str, AgentResult]]:
        yield {"result": await self.invoke_async(prompt, **kwargs)}


class StrandsWorkflowOrchestrator:
    """Advance only through the allow-listed pre-approval Strands graph."""

    def __init__(self, service: WorkflowService) -> None:
        self._service = service

    async def run(self, request: WorkflowRunRequest) -> WorkflowOrchestrationResult:
        """Run a new question until clarification, abstention, block, or approval wait."""

        return await self._run_context(_WorkflowContext(request=request))

    async def resume(
        self,
        request: WorkflowResumeRequest,
    ) -> WorkflowOrchestrationResult:
        """Resume one clarification and advance through the same allow-listed graph."""

        return await self._run_context(_WorkflowContext(request=request))

    async def _run_context(
        self,
        context: _WorkflowContext,
    ) -> WorkflowOrchestrationResult:
        graph = self._build_graph()
        try:
            graph_result = await graph.invoke_async(
                "Advance the fixed Text-to-SQL workflow to its next safe pause.",
                invocation_state={_CONTEXT_KEY: context},
            )
        except ModelProviderError:
            raise
        except Exception:
            raise WorkflowOrchestrationError("Workflow orchestration failed") from None
        _raise_graph_failure(graph_result)
        if context.snapshot is None:
            raise WorkflowOrchestrationError(
                "Workflow graph completed without an authoritative snapshot"
            )
        return WorkflowOrchestrationResult(
            snapshot=context.snapshot,
            executed_nodes=tuple(node.node_id for node in graph_result.execution_order),
            graph_nodes=tuple(graph.nodes),
        )

    def _build_graph(self) -> Graph:
        builder = GraphBuilder()
        builder.add_node(_WorkflowNode(self._understand), "understand")
        builder.add_node(_WorkflowNode(self._retrieve_and_plan), "retrieve_plan")
        builder.add_node(_WorkflowNode(self._generate_candidate), "generate_candidate")
        builder.add_node(_WorkflowNode(self._validate_and_explain), "validate_explain")
        builder.add_edge(
            "understand",
            "retrieve_plan",
            condition=_snapshot_state_is(QuerySessionState.RETRIEVING),
        )
        builder.add_edge(
            "retrieve_plan",
            "generate_candidate",
            condition=_snapshot_state_is(QuerySessionState.PLANNING),
        )
        builder.add_edge(
            "generate_candidate",
            "validate_explain",
            condition=_snapshot_state_is(QuerySessionState.VALIDATING),
        )
        builder.set_entry_point("understand")
        builder.set_max_node_executions(len(_GRAPH_NODES))
        builder.set_execution_timeout(120.0)
        builder.set_node_timeout(90.0)
        return builder.build()

    async def _understand(self, context: _WorkflowContext) -> None:
        if isinstance(context.request, WorkflowResumeRequest):
            context.snapshot = await self._service.resume_with_clarification(
                session_id=context.request.session_id,
                workspace_id=context.request.workspace_id,
                answer=context.request.answer,
            )
        else:
            context.snapshot = await self._service.start(
                workspace_id=context.request.workspace_id,
                question=context.request.question,
            )

    async def _retrieve_and_plan(self, context: _WorkflowContext) -> None:
        snapshot = _require_snapshot(context)
        context.snapshot = await self._service.retrieve_and_plan(
            session_id=snapshot.session.session_id,
            workspace_id=context.request.workspace_id,
            catalog=context.request.catalog,
        )

    async def _generate_candidate(self, context: _WorkflowContext) -> None:
        snapshot = _require_snapshot(context)
        context.snapshot = await self._service.generate_sql_candidate(
            session_id=snapshot.session.session_id,
            workspace_id=context.request.workspace_id,
            dialect=context.request.dialect,
            semantic_version=context.request.semantic_version,
            policy_version=context.request.policy_version,
        )

    async def _validate_and_explain(self, context: _WorkflowContext) -> None:
        snapshot = _require_snapshot(context)
        context.snapshot = await self._service.validate_and_explain(
            session_id=snapshot.session.session_id,
            workspace_id=context.request.workspace_id,
            catalog=context.request.catalog,
        )


def _context_from(invocation_state: Any) -> _WorkflowContext:
    if not isinstance(invocation_state, dict):
        raise RuntimeError("Workflow graph invocation state is missing")
    context = invocation_state.get(_CONTEXT_KEY)
    if not isinstance(context, _WorkflowContext):
        raise RuntimeError("Workflow graph context is missing")
    return context


def _require_snapshot(context: _WorkflowContext) -> WorkflowSnapshot:
    if context.snapshot is None:
        raise RuntimeError("A prior workflow node did not produce a snapshot")
    return context.snapshot


def _snapshot_state_is(
    expected: QuerySessionState,
) -> EdgeConditionWithContext:
    def condition(
        state: GraphState,
        *,
        invocation_state: dict[str, Any],
        **kwargs: Any,
    ) -> bool:
        del state
        del kwargs
        context = _context_from(invocation_state)
        return context.snapshot is not None and context.snapshot.session.state is expected

    return condition


def _node_result() -> AgentResult:
    return AgentResult(
        stop_reason="end_turn",
        message={"role": "assistant", "content": [{"text": "Workflow stage completed"}]},
        metrics=EventLoopMetrics(),
        state={},
    )


def _raise_graph_failure(graph_result: GraphResult) -> None:
    for node_result in graph_result.results.values():
        error = node_result.result
        if isinstance(error, ModelProviderError):
            raise error
        if isinstance(error, Exception):
            raise WorkflowOrchestrationError("Workflow orchestration failed") from error
    if graph_result.status is not Status.COMPLETED:
        raise WorkflowOrchestrationError("Workflow orchestration failed")


__all__ = [
    "StrandsWorkflowOrchestrator",
    "WorkflowOrchestrationError",
    "WorkflowOrchestrationResult",
    "WorkflowResumeRequest",
    "WorkflowRunRequest",
]
