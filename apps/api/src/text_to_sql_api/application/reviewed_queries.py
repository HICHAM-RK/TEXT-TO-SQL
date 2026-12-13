"""Stage 2 reviewed-query lifecycle use cases."""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Protocol

from text_to_sql_api.application.contracts import (
    CommandClaim,
    CommandClaimDecision,
    CommandClaimStatus,
    ExecutionClaim,
    ExecutionClaimStatus,
    ProgressEvent,
    ProgressEventDraft,
    ProgressStage,
    ProgressStatus,
    QueryLimits,
    QueryResult,
    QueryResultPage,
)
from text_to_sql_api.application.csv_exports import render_safe_csv
from text_to_sql_api.application.csv_questions import (
    ClarifyQuestion,
    aggregate_question,
    regroup_question,
)
from text_to_sql_api.application.csv_questions import ReviewedArtifact as ReviewedArtifact
from text_to_sql_api.application.csv_sources import ActiveCsvSource, CsvSourceService
from text_to_sql_api.application.errors import (
    ConcurrentSessionUpdateError,
    IdempotencyConflictError,
    IdempotencyInProgressError,
)
from text_to_sql_api.application.ports import (
    AuditStore,
    CandidateValidator,
    CommandClaimStore,
    ExecutionClaimStore,
    ProgressEventStore,
    ResultStore,
)
from text_to_sql_api.application.ports import DataSource as DataSourcePort
from text_to_sql_api.domain import (
    Approval,
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    CandidateBinding,
    DomainError,
    DuplicateAuditEventError,
    EvidenceBundle,
    EvidenceKind,
    EvidenceReference,
    ExecutionAttemptFailedError,
    ExecutionContext,
    InvalidTransitionError,
    QueryPlan,
    QueryResultSummary,
    QuerySession,
    QuerySessionState,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
    authorize_execution,
    validate_query_plan,
)
from text_to_sql_api.domain.saved_insight import InsightChart

PREVIEW_PREFIX = "Preview up to 3 rows from "
PREVIEW_OWNER = "csv-table-preview"
REVIEWED_QUESTION = "What is net revenue by region?"
REVIEWED_JOIN_QUESTION = "What is net revenue by customer segment?"
REVIEWED_SQL = """SELECT
  region,
  SUM(net_revenue) AS net_revenue
FROM uploaded_data
GROUP BY region
ORDER BY region"""
REVIEWED_SEMANTIC_VERSION = "stage2-reviewed-query-v1"
REVIEWED_POLICY_VERSION = "stage2-reviewed-read-v1"


class CandidateValidatorFactory(Protocol):
    """Build one deterministic validator bound to a resolved Data Source."""

    def __call__(self, data_source: DataSourcePort) -> CandidateValidator: ...


@dataclass(frozen=True, slots=True)
class ReviewedQuerySnapshot:
    """Server-authoritative state exposed for one reviewed Query Session."""

    source_id: str
    question: str
    session: QuerySession
    evidence: EvidenceBundle | None
    plan: QueryPlan | None
    candidate: SQLCandidate | None
    validation: ValidationReport | None
    result: QueryResult | None
    result_summary: QueryResultSummary | None = None
    parent_session_id: str | None = None
    requested_model_assistance: bool = False
    resolved_question: str | None = None
    presentation: InsightChart | None = None


@dataclass(slots=True)
class _ReviewedQueryEntry:
    snapshot: ReviewedQuerySnapshot
    version: int


@dataclass(frozen=True, slots=True)
class ReviewedQueryRecord:
    """One optimistic-lock version of a durable Query Session snapshot."""

    snapshot: ReviewedQuerySnapshot
    version: int


class ReviewedQueryRepository(Protocol):
    """Persist authoritative Query Sessions without complete result rows."""

    async def create(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        created_at: datetime,
    ) -> ReviewedQueryRecord: ...

    async def save(
        self,
        snapshot: ReviewedQuerySnapshot,
        *,
        expected_version: int,
        updated_at: datetime,
    ) -> ReviewedQueryRecord: ...

    async def get(
        self,
        *,
        workspace_id: str,
        session_id: str,
    ) -> ReviewedQueryRecord | None: ...


@dataclass(frozen=True, slots=True)
class _ExecutionOutcome:
    snapshot: ReviewedQuerySnapshot
    execution_id: str


class ReviewedQueryService:
    """Run one versioned reviewed query through approval and bounded execution."""

    def __init__(
        self,
        *,
        csv_sources: CsvSourceService,
        validator_factory: CandidateValidatorFactory,
        audit_store: AuditStore,
        execution_claim_store: ExecutionClaimStore,
        progress_event_store: ProgressEventStore,
        result_store: ResultStore,
        query_repository: ReviewedQueryRepository,
        audit_event_id_factory: Callable[[], str],
        execution_id_factory: Callable[[], str],
        session_id_factory: Callable[[], str],
        clock: Callable[[], datetime],
        limits: QueryLimits,
        model_planner: Callable[[str, ActiveCsvSource], Awaitable[ReviewedArtifact | None]]
        | None = None,
        command_claim_store: CommandClaimStore | None = None,
    ) -> None:
        self._model_planner = model_planner
        self._csv_sources = csv_sources
        self._validator_factory = validator_factory
        self._audit_store = audit_store
        self._execution_claim_store = execution_claim_store
        self._progress_event_store = progress_event_store
        self._result_store = result_store
        self._query_repository = query_repository
        self._audit_event_id_factory = audit_event_id_factory
        self._execution_id_factory = execution_id_factory
        self._session_id_factory = session_id_factory
        self._clock = clock
        self._limits = limits
        self._command_claim_store = command_claim_store
        self._entries: dict[str, _ReviewedQueryEntry] = {}

    async def reconcile_unresolved_executions(self) -> None:
        """Classify attempts interrupted before their idempotency claim was finalized."""

        for claim in await self._execution_claim_store.list_unresolved():
            execution_id = claim.execution_id
            if execution_id is None:
                raise RuntimeError("Unresolved execution claim has no execution identifier")
            record = await self._query_repository.get(
                workspace_id=claim.workspace_id,
                session_id=claim.session_id,
            )
            if record is None:
                raise RuntimeError("Unresolved execution claim has no authoritative Query Session")
            snapshot = record.snapshot
            candidate = snapshot.candidate
            if candidate is None:
                raise RuntimeError("Unresolved execution claim has no SQL Candidate")
            trail = await self._audit_store.read(
                workspace_id=claim.workspace_id,
                session_id=claim.session_id,
            )
            execution_events = tuple(
                event for event in trail.events if event.execution_id == execution_id
            )
            event_kinds = {event.kind for event in execution_events}
            if (
                AuditEventKind.EXECUTION_SUCCEEDED in event_kinds
                and snapshot.session.state is QuerySessionState.SUCCEEDED
            ):
                await self._execution_claim_store.complete(
                    workspace_id=claim.workspace_id,
                    key_hash=claim.key_hash,
                    request_fingerprint=claim.request_fingerprint,
                    execution_id=execution_id,
                    completed_at=self._clock(),
                )
                continue
            if (
                AuditEventKind.EXECUTION_FAILED in event_kinds
                and snapshot.session.state is QuerySessionState.FAILED
            ):
                await self._execution_claim_store.reject(
                    workspace_id=claim.workspace_id,
                    key_hash=claim.key_hash,
                    request_fingerprint=claim.request_fingerprint,
                    rejection_type=ExecutionAttemptFailedError.__name__,
                    rejection_message="Execution failed without exposing private source details",
                    rejected_at=self._clock(),
                    execution_id=execution_id,
                )
                continue

            binding = candidate.binding
            if AuditEventKind.EXECUTION_ATTEMPTED not in event_kinds:
                await self._append_recovery_audit(
                    claim=claim,
                    kind=AuditEventKind.EXECUTION_ATTEMPTED,
                    binding=binding,
                    status="attempted",
                )
            if AuditEventKind.EXECUTION_OUTCOME_UNKNOWN not in event_kinds:
                await self._append_recovery_audit(
                    claim=claim,
                    kind=AuditEventKind.EXECUTION_OUTCOME_UNKNOWN,
                    binding=binding,
                    status="unknown",
                )
            progress = await self._progress_event_store.read_after(
                workspace_id=claim.workspace_id,
                session_id=claim.session_id,
                after_event_id=None,
                limit=100,
            )
            artifact_reference = f"execution:{execution_id}"
            if not any(
                event.status is ProgressStatus.UNKNOWN
                and event.artifact_reference == artifact_reference
                for event in progress
            ):
                await self._append_progress(
                    workspace_id=claim.workspace_id,
                    session_id=claim.session_id,
                    stage=ProgressStage.EXECUTE,
                    status=ProgressStatus.UNKNOWN,
                    display_message=(
                        "Execution outcome is unknown and will not be retried automatically"
                    ),
                    artifact_reference=artifact_reference,
                )
            await self._execution_claim_store.mark_unknown(
                workspace_id=claim.workspace_id,
                key_hash=claim.key_hash,
                request_fingerprint=claim.request_fingerprint,
                execution_id=execution_id,
                reconciled_at=self._clock(),
            )

    async def reconcile_unresolved_commands(self) -> None:
        """Resolve interrupted command claims from authoritative session state."""

        store = self._command_claim_store
        if store is None:
            return
        for claim in await store.list_unresolved():
            applied_fingerprint: str | None = None
            record = await self._query_repository.get(
                workspace_id=claim.workspace_id,
                session_id=claim.session_id,
            )
            if record is not None:
                snapshot = record.snapshot
                if claim.command_kind == "start":
                    applied_fingerprint = _command_request_fingerprint(
                        command_kind="start",
                        workspace_id=claim.workspace_id,
                        session_id=None,
                        payload=_start_payload(
                            snapshot.source_id,
                            snapshot.question,
                            snapshot.parent_session_id,
                            snapshot.requested_model_assistance,
                        ),
                    )
                elif claim.command_kind == "revise_sql" and snapshot.candidate is not None:
                    applied_fingerprint = _command_request_fingerprint(
                        command_kind="revise_sql",
                        workspace_id=claim.workspace_id,
                        session_id=claim.session_id,
                        payload=(snapshot.candidate.sql,),
                    )
                elif (
                    claim.command_kind == "approve"
                    and snapshot.candidate is not None
                    and snapshot.session.approval is not None
                ):
                    applied_fingerprint = _command_request_fingerprint(
                        command_kind="approve",
                        workspace_id=claim.workspace_id,
                        session_id=claim.session_id,
                        payload=(
                            str(snapshot.session.candidate_revision),
                            snapshot.candidate.binding.candidate_fingerprint,
                        ),
                    )
            if applied_fingerprint == claim.request_fingerprint:
                await store.complete(
                    workspace_id=claim.workspace_id,
                    key_hash=claim.key_hash,
                    request_fingerprint=claim.request_fingerprint,
                    completed_at=self._clock(),
                )
            else:
                await store.mark_unknown(
                    workspace_id=claim.workspace_id,
                    key_hash=claim.key_hash,
                    request_fingerprint=claim.request_fingerprint,
                    reconciled_at=self._clock(),
                )

    async def _append_recovery_audit(
        self,
        *,
        claim: ExecutionClaim,
        kind: AuditEventKind,
        binding: CandidateBinding,
        status: str,
    ) -> None:
        execution_id = claim.execution_id
        if execution_id is None:
            raise RuntimeError("Recovery audit requires an execution identifier")
        try:
            await self._append_audit(
                session_id=claim.session_id,
                workspace_id=claim.workspace_id,
                actor_type=AuditActorType.SYSTEM,
                kind=kind,
                binding=binding,
                execution_id=execution_id,
                status=status,
                event_id=f"recovery:{execution_id}:{kind.value}",
            )
        except DuplicateAuditEventError:
            return

    async def start(
        self,
        *,
        workspace_id: str,
        source_id: str,
        question: str,
        manual: ReviewedArtifact | None = None,
        parent_session_id: str | None = None,
        use_model: bool = False,
        idempotency_key: str | None = None,
    ) -> ReviewedQuerySnapshot:
        """Prepare the reviewed query or abstain from every unsupported question."""

        session_id = self._session_id_factory()
        if not session_id:
            raise ValueError("Generated Query Session identifier is invalid")
        if self._command_claim_store is None or idempotency_key is None:
            return await self._start_once(
                workspace_id=workspace_id,
                source_id=source_id,
                question=question,
                manual=manual,
                parent_session_id=parent_session_id,
                use_model=use_model,
                session_id=session_id,
            )
        fingerprint = _command_request_fingerprint(
            command_kind="start",
            workspace_id=workspace_id,
            session_id=None,
            payload=_start_payload(source_id, question, parent_session_id, use_model),
        )
        decision, key_hash = await self._claim_command(
            workspace_id=workspace_id,
            session_id=session_id,
            command_kind="start",
            request_fingerprint=fingerprint,
            idempotency_key=idempotency_key,
        )
        if not decision.acquired:
            return await self._replay_command(decision.claim, fingerprint)
        try:
            snapshot = await self._start_once(
                workspace_id=workspace_id,
                source_id=source_id,
                question=question,
                manual=manual,
                parent_session_id=parent_session_id,
                use_model=use_model,
                session_id=session_id,
            )
        except (DomainError, ConcurrentSessionUpdateError, LookupError, ValueError) as error:
            await self._reject_command(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=fingerprint,
                error=error,
            )
            raise
        await self._complete_command(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=fingerprint,
        )
        return snapshot

    async def _start_once(
        self,
        *,
        workspace_id: str,
        source_id: str,
        question: str,
        manual: ReviewedArtifact | None = None,
        parent_session_id: str | None = None,
        use_model: bool = False,
        session_id: str,
    ) -> ReviewedQuerySnapshot:
        """Apply one start command after its idempotency claim is acquired."""

        if session_id in self._entries:
            raise ValueError("Generated Query Session identifier already exists")

        active_source = self._csv_sources.resolve_active(
            workspace_id=workspace_id,
            source_id=source_id,
        )

        session = QuerySession.create(
            session_id=session_id,
            workspace_id=workspace_id,
        ).transition_to(QuerySessionState.UNDERSTANDING)
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.STARTED,
            display_message="Understanding the question",
        )
        clarification = None
        resolved = None
        try:
            if parent_session_id:
                previous = await self.get(workspace_id=workspace_id, session_id=parent_session_id)
                if previous.source_id != source_id:
                    raise LookupError("Previous analysis is unavailable in this collection")
                if (
                    previous.candidate is None
                    or previous.session.candidate_revision != 1
                    or previous.session.state != QuerySessionState.SUCCEEDED
                    or previous.candidate.binding.catalog_version
                    != active_source.snapshot.catalog.version
                ):
                    raise ClarifyQuestion(
                        "The previous query or catalog changed. Ask a standalone question."
                    )
                resolved = regroup_question(
                    previous.resolved_question or previous.question, question
                )
                if resolved is None:
                    raise ClarifyQuestion("Specify the new grouping, for example: Now by region.")
            artifact = manual or reviewed_artifact(resolved or question, active_source)
            if artifact is None and use_model:
                if self._model_planner is None:
                    raise ClarifyQuestion(
                        "Model assistance is unconfigured. Try a catalog aggregate."
                    )
                artifact = await self._model_planner(resolved or question, active_source)
        except ClarifyQuestion as error:
            artifact = None
            clarification = str(error)
        if artifact is None:
            session = session.transition_to(
                QuerySessionState.NEEDS_CLARIFICATION
                if clarification
                else QuerySessionState.ABSTAINED
            )
            await self._append_progress(
                workspace_id=workspace_id,
                session_id=session_id,
                stage=ProgressStage.UNDERSTAND,
                status=ProgressStatus.BLOCKED,
                display_message=clarification
                or "The question is unsupported or needs clarification",
            )
            snapshot = ReviewedQuerySnapshot(
                source_id=source_id,
                question=question,
                parent_session_id=parent_session_id,
                requested_model_assistance=use_model,
                resolved_question=resolved,
                session=session,
                evidence=None,
                plan=None,
                candidate=None,
                validation=None,
                result=None,
            )
            record = await self._query_repository.create(
                snapshot,
                created_at=self._clock(),
            )
            self._entries[session_id] = _ReviewedQueryEntry(snapshot, record.version)
            return snapshot

        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.COMPLETED,
            display_message="Question understood",
        )
        session = session.transition_to(QuerySessionState.RETRIEVING)
        evidence = EvidenceBundle(
            bundle_id=f"{session_id}-evidence-1",
            workspace_id=workspace_id,
            references=(
                EvidenceReference(
                    reference_id=f"{session_id}-catalog",
                    kind=EvidenceKind.CATALOG,
                    owner_id=source_id,
                    version=active_source.snapshot.catalog.version,
                    excerpt=artifact.catalog_excerpt,
                    retrieval_reason="Required relation and fields for the reviewed query",
                    relevance_score=1.0,
                ),
            )
            + (
                ()
                if manual or artifact.owner_id in {"catalog-aggregate", "model-catalog-query"}
                else (
                    EvidenceReference(
                        reference_id=f"{session_id}-reviewed-query",
                        kind=EvidenceKind.VERIFIED_QUERY,
                        owner_id=artifact.owner_id,
                        version="v1",
                        excerpt=question,
                        retrieval_reason="Fixed CSV table preview"
                        if artifact.owner_id == PREVIEW_OWNER
                        else "Exact match to the approved Stage 2 query",
                        relevance_score=1.0,
                    ),
                )
            ),
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.RETRIEVE,
            status=ProgressStatus.COMPLETED,
            display_message="Approved evidence retrieved",
            artifact_reference=f"evidence:{evidence.bundle_id}",
        )

        session = session.transition_to(QuerySessionState.PLANNING)
        plan = validate_query_plan(
            QueryPlan(
                plan_id=f"{session_id}-plan-1",
                source_id=source_id,
                catalog_version=active_source.snapshot.catalog.version,
                relation_names=artifact.relation_names,
                relationship_ids=artifact.relationship_ids,
                selected_fields=artifact.selected_fields,
                unresolved_assumptions=(),
            ),
            active_source.snapshot.catalog,
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.PLAN,
            status=ProgressStatus.COMPLETED,
            display_message="A catalog-grounded query plan is ready",
            artifact_reference=f"plan:{plan.plan_id}",
        )
        candidate = SQLCandidate.create(
            candidate_id=f"{session_id}-candidate-1",
            sql=artifact.sql,
            dialect="duckdb",
            source_id=source_id,
            catalog_version=active_source.snapshot.catalog.version,
            semantic_version=REVIEWED_SEMANTIC_VERSION,
            policy_version=REVIEWED_POLICY_VERSION,
            evidence_bundle_id=evidence.bundle_id,
            query_plan_id=plan.plan_id,
            author=SQLCandidateAuthor.AGENT
            if artifact.owner_id in {"catalog-aggregate", "model-catalog-query"}
            else SQLCandidateAuthor.USER,
        )
        session = session.prepare_candidate(candidate)
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.VALIDATE,
            status=ProgressStatus.STARTED,
            display_message="Validating the SQL candidate",
            artifact_reference=f"candidate:{candidate.candidate_id}",
        )
        validation = await self._validator_factory(active_source.adapter).validate(
            candidate,
            plan,
            active_source.snapshot.catalog,
        )
        session = session.record_validation(validation)
        await self._append_validation_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            candidate=candidate,
            validation=validation,
        )
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.SYSTEM
            if candidate.author == SQLCandidateAuthor.AGENT
            else AuditActorType.USER,
            kind=AuditEventKind.CANDIDATE_CREATED,
            binding=candidate.binding,
            execution_id=None,
            status=candidate.author.value,
        )
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.SYSTEM,
            kind=AuditEventKind.VALIDATION_COMPLETED,
            binding=candidate.binding,
            execution_id=None,
            status=validation.disposition.value,
        )
        snapshot = ReviewedQuerySnapshot(
            source_id=source_id,
            question=question,
            parent_session_id=parent_session_id,
            requested_model_assistance=use_model,
            resolved_question=resolved,
            session=session,
            evidence=evidence,
            plan=plan,
            candidate=candidate,
            validation=validation,
            result=None,
        )
        record = await self._query_repository.create(
            snapshot,
            created_at=self._clock(),
        )
        self._entries[session_id] = _ReviewedQueryEntry(snapshot, record.version)
        return snapshot

    async def revise_sql(
        self,
        *,
        session_id: str,
        workspace_id: str,
        sql: str,
        idempotency_key: str | None = None,
    ) -> ReviewedQuerySnapshot:
        """Create and revalidate a user-authored SQL Candidate revision."""

        if self._command_claim_store is None or idempotency_key is None:
            return await self._revise_sql_once(
                session_id=session_id,
                workspace_id=workspace_id,
                sql=sql,
            )
        fingerprint = _command_request_fingerprint(
            command_kind="revise_sql",
            workspace_id=workspace_id,
            session_id=session_id,
            payload=(sql,),
        )
        decision, key_hash = await self._claim_command(
            workspace_id=workspace_id,
            session_id=session_id,
            command_kind="revise_sql",
            request_fingerprint=fingerprint,
            idempotency_key=idempotency_key,
        )
        if not decision.acquired:
            return await self._replay_command(decision.claim, fingerprint)
        try:
            snapshot = await self._revise_sql_once(
                session_id=session_id,
                workspace_id=workspace_id,
                sql=sql,
            )
        except (DomainError, ConcurrentSessionUpdateError, LookupError, ValueError) as error:
            await self._reject_command(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=fingerprint,
                error=error,
            )
            raise
        await self._complete_command(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=fingerprint,
        )
        return snapshot

    async def _revise_sql_once(
        self,
        *,
        session_id: str,
        workspace_id: str,
        sql: str,
    ) -> ReviewedQuerySnapshot:
        """Apply one SQL revision after its idempotency claim is acquired."""

        entry = await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        snapshot = entry.snapshot
        if snapshot.candidate is None or snapshot.plan is None or snapshot.evidence is None:
            raise InvalidTransitionError("Query Session has no SQL Candidate available to revise")

        if any(
            ref.owner_id == PREVIEW_OWNER and ref.kind is EvidenceKind.VERIFIED_QUERY
            for ref in snapshot.evidence.references
        ):
            raise InvalidTransitionError("Table previews use a fixed read-only query")

        active_source = self._csv_sources.resolve_active(
            workspace_id=workspace_id,
            source_id=snapshot.candidate.binding.source_id,
        )
        candidate = SQLCandidate.create(
            candidate_id=f"{session_id}-candidate-{snapshot.session.candidate_revision + 1}",
            sql=sql,
            dialect=snapshot.candidate.dialect,
            source_id=snapshot.candidate.binding.source_id,
            catalog_version=snapshot.candidate.binding.catalog_version,
            semantic_version=snapshot.candidate.binding.semantic_version,
            policy_version=snapshot.candidate.binding.policy_version,
            evidence_bundle_id=snapshot.evidence.bundle_id,
            query_plan_id=snapshot.plan.plan_id,
            author=SQLCandidateAuthor.USER,
        )
        session = snapshot.session.prepare_candidate(candidate)
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.VALIDATE,
            status=ProgressStatus.STARTED,
            display_message="Validating the revised SQL candidate",
            artifact_reference=f"candidate:{candidate.candidate_id}",
        )
        validation = await self._validator_factory(active_source.adapter).validate(
            candidate,
            snapshot.plan,
            active_source.snapshot.catalog,
        )
        session = session.record_validation(validation)
        await self._append_validation_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            candidate=candidate,
            validation=validation,
        )
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.USER,
            kind=AuditEventKind.CANDIDATE_CREATED,
            binding=candidate.binding,
            execution_id=None,
            status=candidate.author.value,
        )
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.SYSTEM,
            kind=AuditEventKind.VALIDATION_COMPLETED,
            binding=candidate.binding,
            execution_id=None,
            status=validation.disposition.value,
        )
        await self._save_entry(
            entry,
            replace(
                snapshot,
                result_summary=None,
                presentation=None,
                session=session,
                evidence=snapshot.evidence,
                plan=snapshot.plan,
                candidate=candidate,
                validation=validation,
                result=None,
            ),
        )
        await self._result_store.delete(workspace_id=workspace_id, session_id=session_id)
        return entry.snapshot

    async def approve(
        self,
        *,
        session_id: str,
        workspace_id: str,
        idempotency_key: str | None = None,
    ) -> ReviewedQuerySnapshot:
        """Grant approval for the exact current reviewed candidate."""

        if self._command_claim_store is None or idempotency_key is None:
            return await self._approve_once(session_id=session_id, workspace_id=workspace_id)
        current = await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        candidate = current.snapshot.candidate
        candidate_fingerprint = (
            candidate.binding.candidate_fingerprint if candidate is not None else "no-candidate"
        )
        fingerprint = _command_request_fingerprint(
            command_kind="approve",
            workspace_id=workspace_id,
            session_id=session_id,
            payload=(
                str(current.snapshot.session.candidate_revision),
                candidate_fingerprint,
            ),
        )
        decision, key_hash = await self._claim_command(
            workspace_id=workspace_id,
            session_id=session_id,
            command_kind="approve",
            request_fingerprint=fingerprint,
            idempotency_key=idempotency_key,
        )
        if not decision.acquired:
            return await self._replay_command(decision.claim, fingerprint)
        try:
            snapshot = await self._approve_once(
                session_id=session_id,
                workspace_id=workspace_id,
            )
        except (DomainError, ConcurrentSessionUpdateError, LookupError, ValueError) as error:
            await self._reject_command(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=fingerprint,
                error=error,
            )
            raise
        await self._complete_command(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=fingerprint,
        )
        return snapshot

    async def _approve_once(
        self,
        *,
        session_id: str,
        workspace_id: str,
    ) -> ReviewedQuerySnapshot:
        """Apply one approval after its idempotency claim is acquired."""

        entry = await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        candidate = entry.snapshot.candidate
        validation = entry.snapshot.validation
        if candidate is None or validation is None:
            raise InvalidTransitionError("Query Session has no candidate available for approval")
        approval = Approval.grant(
            approval_id=f"{session_id}-approval-{entry.snapshot.session.candidate_revision}",
            candidate=candidate,
            validation=validation,
            granted_at=self._clock(),
        )
        session = entry.snapshot.session.record_approval(approval)
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.USER,
            kind=AuditEventKind.APPROVAL_GRANTED,
            binding=candidate.binding,
            execution_id=None,
            status=approval.status.value,
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.AWAIT_APPROVAL,
            status=ProgressStatus.COMPLETED,
            display_message="Approval granted for the exact validated candidate",
            artifact_reference=f"approval:{approval.approval_id}",
        )
        await self._save_entry(entry, _replace_session(entry.snapshot, session))
        return entry.snapshot

    async def _claim_command(
        self,
        *,
        workspace_id: str,
        session_id: str,
        command_kind: str,
        request_fingerprint: str,
        idempotency_key: str,
    ) -> tuple[CommandClaimDecision, str]:
        store = self._command_claim_store
        if store is None:
            raise RuntimeError("Command idempotency store is not configured")
        if not idempotency_key or len(idempotency_key) > 200:
            raise ValueError("Idempotency key must contain between 1 and 200 characters")
        key_hash = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
        claimed_at = self._clock()
        decision = await store.claim(
            CommandClaim(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=request_fingerprint,
                command_kind=command_kind,
                session_id=session_id,
                status=CommandClaimStatus.IN_FLIGHT,
                created_at=claimed_at,
                updated_at=claimed_at,
            )
        )
        return decision, key_hash

    async def _replay_command(
        self,
        claim: CommandClaim,
        request_fingerprint: str,
    ) -> ReviewedQuerySnapshot:
        if claim.request_fingerprint != request_fingerprint:
            raise IdempotencyConflictError(
                "Idempotency key is already bound to a different command"
            )
        if claim.status is CommandClaimStatus.COMPLETED:
            return (
                await self._entry_for(
                    session_id=claim.session_id,
                    workspace_id=claim.workspace_id,
                )
            ).snapshot
        if claim.status is CommandClaimStatus.REJECTED:
            raise _replayed_command_error(claim.rejection_type, claim.rejection_message)
        raise IdempotencyInProgressError("Command is still in progress or its outcome is unknown")

    async def _complete_command(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
    ) -> None:
        store = self._command_claim_store
        if store is None:
            raise RuntimeError("Command idempotency store is not configured")
        await store.complete(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            completed_at=self._clock(),
        )

    async def _reject_command(
        self,
        *,
        workspace_id: str,
        key_hash: str,
        request_fingerprint: str,
        error: Exception,
    ) -> None:
        store = self._command_claim_store
        if store is None:
            raise RuntimeError("Command idempotency store is not configured")
        await store.reject(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            rejection_type=type(error).__name__,
            rejection_message=str(error),
            rejected_at=self._clock(),
        )

    async def execute(
        self,
        *,
        session_id: str,
        workspace_id: str,
        idempotency_key: str,
    ) -> ReviewedQuerySnapshot:
        """Execute once and replay the outcome for an identical command key."""

        if not idempotency_key or len(idempotency_key) > 200:
            raise ValueError("Idempotency key must contain between 1 and 200 characters")

        entry = await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        request_fingerprint = _execution_request_fingerprint(
            session_id=session_id,
            workspace_id=workspace_id,
            snapshot=entry.snapshot,
        )
        key_hash = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
        claimed_at = self._clock()
        decision = await self._execution_claim_store.claim(
            ExecutionClaim(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=request_fingerprint,
                session_id=session_id,
                status=ExecutionClaimStatus.IN_FLIGHT,
                created_at=claimed_at,
                updated_at=claimed_at,
            )
        )
        claim = decision.claim
        if claim.request_fingerprint != request_fingerprint:
            raise IdempotencyConflictError(
                "Idempotency key is already bound to a different execution command"
            )
        if not decision.acquired:
            if claim.status is ExecutionClaimStatus.COMPLETED:
                return entry.snapshot
            if claim.status is ExecutionClaimStatus.REJECTED:
                raise _replayed_domain_error(claim.rejection_type, claim.rejection_message)
            raise IdempotencyInProgressError(
                "Execution command is still in progress or its outcome is unknown"
            )

        execution_id = self._execution_id_factory()
        if not execution_id:
            raise ValueError("Generated execution identifier is invalid")
        await self._execution_claim_store.mark_attempted(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            execution_id=execution_id,
            attempted_at=self._clock(),
        )

        try:
            outcome = await self._execute_once(
                session_id=session_id,
                workspace_id=workspace_id,
                entry=entry,
                execution_id=execution_id,
            )
        except (DomainError, ConcurrentSessionUpdateError) as error:
            await self._execution_claim_store.reject(
                workspace_id=workspace_id,
                key_hash=key_hash,
                request_fingerprint=request_fingerprint,
                rejection_type=type(error).__name__,
                rejection_message=str(error),
                rejected_at=self._clock(),
                execution_id=execution_id,
            )
            raise

        await self._execution_claim_store.complete(
            workspace_id=workspace_id,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            execution_id=outcome.execution_id,
            completed_at=self._clock(),
        )
        return outcome.snapshot

    async def _execute_once(
        self,
        *,
        session_id: str,
        workspace_id: str,
        entry: _ReviewedQueryEntry,
        execution_id: str,
    ) -> _ExecutionOutcome:
        """Consume one exact approval and execute through the Data Source boundary."""

        snapshot = entry.snapshot
        if (
            snapshot.session.state is not QuerySessionState.AWAITING_APPROVAL
            or snapshot.session.approval is None
            or snapshot.candidate is None
            or snapshot.validation is None
        ):
            candidate = snapshot.candidate
            await self._append_audit(
                session_id=session_id,
                workspace_id=workspace_id,
                actor_type=AuditActorType.USER,
                kind=AuditEventKind.EXECUTION_BLOCKED,
                binding=candidate.binding if candidate is not None else None,
                execution_id=None,
                status="not_ready",
            )
            await self._append_progress(
                workspace_id=workspace_id,
                session_id=session_id,
                stage=ProgressStage.EXECUTE,
                status=ProgressStatus.BLOCKED,
                display_message="Execution is blocked until validation and approval are current",
            )
            raise InvalidTransitionError("Query Session is not ready for execution")

        active_source = self._csv_sources.resolve_active(
            workspace_id=workspace_id,
            source_id=snapshot.candidate.binding.source_id,
        )
        authorization = authorize_execution(
            context=ExecutionContext(
                source_id=active_source.snapshot.source.source_id,
                source_status=active_source.snapshot.source.status,
                catalog_version=active_source.snapshot.catalog.version,
                semantic_version=REVIEWED_SEMANTIC_VERSION,
                policy_version=REVIEWED_POLICY_VERSION,
            ),
            candidate=snapshot.candidate,
            validation=snapshot.validation,
            approval=snapshot.session.approval,
            attempted_at=self._clock(),
        )
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.USER,
            kind=AuditEventKind.EXECUTION_ATTEMPTED,
            binding=snapshot.candidate.binding,
            execution_id=execution_id,
            status="attempted",
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.EXECUTE,
            status=ProgressStatus.STARTED,
            display_message="Executing the approved bounded query",
            artifact_reference=f"execution:{execution_id}",
        )
        executing = snapshot.session.begin_execution(authorization)
        await self._save_entry(entry, _replace_session(snapshot, executing))
        try:
            result = await active_source.adapter.execute(authorization, self._limits)
        except Exception:
            await self._append_audit(
                session_id=session_id,
                workspace_id=workspace_id,
                actor_type=AuditActorType.SYSTEM,
                kind=AuditEventKind.EXECUTION_FAILED,
                binding=snapshot.candidate.binding,
                execution_id=execution_id,
                status="failed",
            )
            await self._append_progress(
                workspace_id=workspace_id,
                session_id=session_id,
                stage=ProgressStage.EXECUTE,
                status=ProgressStatus.FAILED,
                display_message="Execution failed without exposing private source details",
                artifact_reference=f"execution:{execution_id}",
            )
            await self._save_entry(
                entry,
                _replace_session(
                    entry.snapshot,
                    executing.transition_to(QuerySessionState.FAILED),
                ),
            )
            raise ExecutionAttemptFailedError(
                "Execution failed without exposing private source details",
                execution_id=execution_id,
            ) from None

        completed = executing.transition_to(QuerySessionState.SUCCEEDED)
        result_summary = _summarize_result(result)
        await self._append_audit(
            session_id=session_id,
            workspace_id=workspace_id,
            actor_type=AuditActorType.SYSTEM,
            kind=AuditEventKind.EXECUTION_SUCCEEDED,
            binding=snapshot.candidate.binding,
            execution_id=execution_id,
            status="succeeded",
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.EXECUTE,
            status=ProgressStatus.COMPLETED,
            display_message="Execution completed within the configured limits",
            artifact_reference=f"execution:{execution_id}",
        )
        await self._result_store.put(
            workspace_id=workspace_id,
            session_id=session_id,
            result=result,
        )
        try:
            await self._save_entry(
                entry,
                replace(
                    snapshot,
                    session=completed,
                    evidence=snapshot.evidence,
                    plan=snapshot.plan,
                    candidate=snapshot.candidate,
                    validation=snapshot.validation,
                    result=result,
                    result_summary=result_summary,
                ),
            )
        except Exception:
            await self._result_store.delete(
                workspace_id=workspace_id,
                session_id=session_id,
            )
            raise
        return _ExecutionOutcome(snapshot=entry.snapshot, execution_id=execution_id)

    async def save_presentation(
        self, workspace_id: str, session_id: str, revision: int, chart: InsightChart
    ) -> None:
        entry = await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        snapshot = entry.snapshot
        summary = snapshot.result_summary
        if (
            snapshot.session.state != QuerySessionState.SUCCEEDED
            or summary is None
            or snapshot.session.candidate_revision != revision
        ):
            raise InvalidTransitionError("Reopen the completed query before saving its view.")
        width = len(summary.columns)
        if (
            chart.sort_column >= width
            or chart.offset >= max(1, summary.row_count)
            or (
                chart.kind != "table"
                and (
                    chart.category == chart.measure
                    or not 0 <= chart.category < width
                    or not 0 <= chart.measure < width
                )
            )
        ):
            raise ValueError("Presentation does not match the query result.")
        if snapshot.presentation != chart:
            await self._save_entry(entry, replace(snapshot, presentation=chart))

    async def export_csv(self, *, session_id: str, workspace_id: str) -> bytes:
        """Serialize only a completed bounded result with formula safeguards."""

        snapshot = (
            await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        ).snapshot
        result = await self._result_store.get(
            workspace_id=workspace_id,
            session_id=session_id,
        )
        if snapshot.session.state is not QuerySessionState.SUCCEEDED or result is None:
            raise InvalidTransitionError("Query Session has no completed result to export")
        return render_safe_csv(result)

    async def result_page(
        self,
        *,
        session_id: str,
        workspace_id: str,
        offset: int,
        limit: int,
    ) -> QueryResultPage:
        """Return one bounded page only while complete result rows remain ephemeral."""

        snapshot = (
            await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        ).snapshot
        if snapshot.session.state is not QuerySessionState.SUCCEEDED:
            raise InvalidTransitionError("Query Session has no completed result")
        page = await self._result_store.page(
            workspace_id=workspace_id,
            session_id=session_id,
            offset=offset,
            limit=limit,
        )
        if page is None:
            raise InvalidTransitionError("Complete result rows are no longer available")
        return page

    async def get(self, *, session_id: str, workspace_id: str) -> ReviewedQuerySnapshot:
        """Return the current server-authoritative Query Session state."""

        return (
            await self._entry_for(
                session_id=session_id,
                workspace_id=workspace_id,
            )
        ).snapshot

    async def progress_after(
        self,
        *,
        session_id: str,
        workspace_id: str,
        after_event_id: int | None,
        limit: int = 100,
    ) -> tuple[ProgressEvent, ...]:
        """Read a bounded safe progress suffix for an owned Query Session."""

        await self._entry_for(session_id=session_id, workspace_id=workspace_id)
        return await self._progress_event_store.read_after(
            workspace_id=workspace_id,
            session_id=session_id,
            after_event_id=after_event_id,
            limit=limit,
        )

    async def _entry_for(
        self,
        *,
        session_id: str,
        workspace_id: str,
    ) -> _ReviewedQueryEntry:
        record = await self._query_repository.get(
            workspace_id=workspace_id,
            session_id=session_id,
        )
        if record is None:
            raise LookupError("Query Session was not found in this workspace")
        entry = self._entries.get(session_id)
        if (
            entry is not None
            and entry.snapshot.session.workspace_id == workspace_id
            and entry.version == record.version
        ):
            return entry
        entry = _ReviewedQueryEntry(snapshot=record.snapshot, version=record.version)
        self._entries[session_id] = entry
        return entry

    async def _save_entry(
        self,
        entry: _ReviewedQueryEntry,
        snapshot: ReviewedQuerySnapshot,
    ) -> None:
        try:
            record = await self._query_repository.save(
                snapshot,
                expected_version=entry.version,
                updated_at=self._clock(),
            )
        except ConcurrentSessionUpdateError:
            self._entries.pop(snapshot.session.session_id, None)
            raise
        entry.snapshot = snapshot
        entry.version = record.version

    async def _append_audit(
        self,
        *,
        session_id: str,
        workspace_id: str,
        actor_type: AuditActorType,
        kind: AuditEventKind,
        binding: CandidateBinding | None,
        execution_id: str | None,
        status: str,
        event_id: str | None = None,
    ) -> None:
        current_event_id = event_id or self._audit_event_id_factory()
        if not current_event_id:
            raise ValueError("Generated Audit Event identifier is invalid")
        await self._audit_store.append(
            AuditEvent(
                event_id=current_event_id,
                session_id=session_id,
                workspace_id=workspace_id,
                actor_type=actor_type,
                kind=kind,
                occurred_at=self._clock(),
                source_id=binding.source_id if binding is not None else None,
                candidate_fingerprint=(
                    binding.candidate_fingerprint if binding is not None else None
                ),
                catalog_version=binding.catalog_version if binding is not None else None,
                semantic_version=binding.semantic_version if binding is not None else None,
                policy_version=binding.policy_version if binding is not None else None,
                execution_id=execution_id,
                status=status,
            )
        )

    async def _append_validation_progress(
        self,
        *,
        workspace_id: str,
        session_id: str,
        candidate: SQLCandidate,
        validation: ValidationReport,
    ) -> None:
        passed = validation.disposition.value == "passed"
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.VALIDATE,
            status=ProgressStatus.COMPLETED if passed else ProgressStatus.BLOCKED,
            display_message=(
                "Deterministic validation passed"
                if passed
                else "Deterministic validation blocked this candidate"
            ),
            artifact_reference=f"candidate:{candidate.candidate_id}",
        )
        if not passed:
            return
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.EXPLAIN,
            status=ProgressStatus.COMPLETED,
            display_message="Safety checks and query evidence are ready for review",
            artifact_reference=f"candidate:{candidate.candidate_id}",
        )
        await self._append_progress(
            workspace_id=workspace_id,
            session_id=session_id,
            stage=ProgressStage.AWAIT_APPROVAL,
            status=ProgressStatus.AWAITING_APPROVAL,
            display_message="Waiting for explicit approval",
            artifact_reference=f"candidate:{candidate.candidate_id}",
        )

    async def _append_progress(
        self,
        *,
        workspace_id: str,
        session_id: str,
        stage: ProgressStage,
        status: ProgressStatus,
        display_message: str,
        artifact_reference: str | None = None,
    ) -> None:
        await self._progress_event_store.append(
            ProgressEventDraft(
                workspace_id=workspace_id,
                session_id=session_id,
                stage=stage,
                status=status,
                display_message=display_message,
                occurred_at=self._clock(),
                artifact_reference=artifact_reference,
            )
        )


def _normalized(question: str) -> str:
    return " ".join(question.split()).casefold()


def _execution_request_fingerprint(
    *,
    session_id: str,
    workspace_id: str,
    snapshot: ReviewedQuerySnapshot,
) -> str:
    candidate_fingerprint = (
        snapshot.candidate.binding.candidate_fingerprint
        if snapshot.candidate is not None
        else "no-candidate"
    )
    material = "\x00".join(
        (
            "execute-v1",
            workspace_id,
            session_id,
            str(snapshot.session.candidate_revision),
            candidate_fingerprint,
        )
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _start_payload(
    source: str, question: str, parent: str | None, use_model: bool
) -> tuple[str, ...]:
    if not parent and not use_model:
        return (source, question)
    return (source, question, parent or "", "model" if use_model else "local")


def _command_request_fingerprint(
    *,
    command_kind: str,
    workspace_id: str,
    session_id: str | None,
    payload: tuple[str, ...],
) -> str:
    material = "\x00".join(
        (
            "command-v1",
            command_kind,
            workspace_id,
            session_id or "",
            *payload,
        )
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _replayed_command_error(
    rejection_type: str | None,
    rejection_message: str | None,
) -> Exception:
    message = rejection_message or "Command was rejected"
    if rejection_type == LookupError.__name__:
        return LookupError(message)
    if rejection_type == ValueError.__name__:
        return ValueError(message)
    if rejection_type == ConcurrentSessionUpdateError.__name__:
        return ConcurrentSessionUpdateError(message)
    if rejection_type == InvalidTransitionError.__name__:
        return InvalidTransitionError(message)
    return DomainError(message)


def _replayed_domain_error(
    rejection_type: str | None,
    rejection_message: str | None,
) -> DomainError:
    message = rejection_message or "Execution command was rejected"
    if rejection_type == InvalidTransitionError.__name__:
        return InvalidTransitionError(message)
    return DomainError(message)


def reviewed_artifact(
    question: str,
    active_source: ActiveCsvSource,
) -> ReviewedArtifact | None:
    catalog = active_source.snapshot.catalog
    relation_fields = {
        relation.name: {field.name for field in relation.fields} for relation in catalog.relations
    }
    if question.startswith(PREVIEW_PREFIX):
        name = question.removeprefix(PREVIEW_PREFIX)
        table = next((item for item in catalog.relations if item.name == name), None)
        if table is None:
            return None
        fields = [
            field.name
            for field in table.fields
            if f"{name}.{field.name}" not in catalog.sensitive_fields
        ][:4]
        if not fields:
            return None
        # Only project exact catalog identifiers. Escape embedded DuckDB quotes.
        projection = ", ".join('"' + field.replace('"', '""') + '"' for field in fields)
        quoted_name = name.replace('"', '""')
        return ReviewedArtifact(
            sql=f'SELECT {projection} FROM "{quoted_name}" LIMIT 3',
            owner_id=PREVIEW_OWNER,
            catalog_excerpt=f"{name}({projection})",
            relation_names=(name,),
            relationship_ids=(),
            selected_fields=tuple(f"{name}.{field}" for field in fields),
        )

    if _normalized(question) == _normalized(REVIEWED_QUESTION):
        matches = [
            name for name, fields in relation_fields.items() if {"region", "net_revenue"} <= fields
        ]
        if not matches:
            return None
        if len(matches) > 1:
            raise ClarifyQuestion(
                "Several tables match. Specify the table for the measure and grouping field."
            )
        relation_name = matches[0]
        sql = f"""SELECT
  region,
  SUM(net_revenue) AS net_revenue
FROM {relation_name}
GROUP BY region
ORDER BY region"""
        return ReviewedArtifact(
            sql=sql,
            owner_id="csv-revenue-by-region",
            catalog_excerpt=f"{relation_name}(region, net_revenue)",
            relation_names=(relation_name,),
            relationship_ids=(),
            selected_fields=(
                f"{relation_name}.region",
                f"{relation_name}.net_revenue",
            ),
        )

    if _normalized(question) != _normalized(REVIEWED_JOIN_QUESTION):
        return aggregate_question(question, active_source.snapshot)
    matches_join: list[ReviewedArtifact] = []
    for relationship in catalog.relationships:
        if relationship.left_fields != ("customer_id",) or relationship.right_fields != (
            "customer_id",
        ):
            continue
        for revenue_relation, segment_relation in (
            (relationship.left_relation, relationship.right_relation),
            (relationship.right_relation, relationship.left_relation),
        ):
            if not {"customer_id", "net_revenue"}.issubset(
                relation_fields.get(revenue_relation, set())
            ) or not {"customer_id", "segment"}.issubset(
                relation_fields.get(segment_relation, set())
            ):
                continue
            sql = f"""SELECT
  customer.segment,
  SUM(revenue.net_revenue) AS net_revenue
FROM {revenue_relation} AS revenue
JOIN {segment_relation} AS customer
  ON revenue.customer_id = customer.customer_id
GROUP BY customer.segment
ORDER BY customer.segment"""
            checked = aggregate_question(
                f"sum {revenue_relation}.net_revenue by {segment_relation}.segment",
                active_source.snapshot,
            )
            if checked is None:
                continue
            matches_join.append(
                ReviewedArtifact(
                    sql=sql,
                    owner_id="csv-revenue-by-customer-segment",
                    catalog_excerpt=(
                        f"{revenue_relation}(customer_id, net_revenue); "
                        f"{segment_relation}(customer_id, segment); "
                        f"relationship={relationship.relationship_id}"
                    ),
                    relation_names=(revenue_relation, segment_relation),
                    relationship_ids=(relationship.relationship_id,),
                    selected_fields=(
                        f"{revenue_relation}.customer_id",
                        f"{revenue_relation}.net_revenue",
                        f"{segment_relation}.customer_id",
                        f"{segment_relation}.segment",
                    ),
                )
            )
    if len(matches_join) > 1:
        raise ClarifyQuestion("Several approved mappings match this question. Specify both tables.")
    return matches_join[0] if matches_join else None


def _replace_session(
    snapshot: ReviewedQuerySnapshot,
    session: QuerySession,
) -> ReviewedQuerySnapshot:
    return replace(snapshot, session=session)


def _summarize_result(result: QueryResult) -> QueryResultSummary:
    row_count = len(result.rows)
    column_count = len(result.columns)
    row_label = "row" if row_count == 1 else "rows"
    column_label = "column" if column_count == 1 else "columns"
    return QueryResultSummary(
        columns=result.columns,
        row_count=row_count,
        is_truncated=result.is_truncated,
        display_summary=(f"Returned {row_count} {row_label} across {column_count} {column_label}"),
    )


__all__ = [
    "CandidateValidatorFactory",
    "REVIEWED_JOIN_QUESTION",
    "REVIEWED_POLICY_VERSION",
    "REVIEWED_QUESTION",
    "REVIEWED_SEMANTIC_VERSION",
    "REVIEWED_SQL",
    "ReviewedArtifact",
    "reviewed_artifact",
    "ReviewedQueryService",
    "ReviewedQuerySnapshot",
]
