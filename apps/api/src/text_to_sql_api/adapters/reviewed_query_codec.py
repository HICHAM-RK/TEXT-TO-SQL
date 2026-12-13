"""Versioned JSON codec for durable, row-free Query Session snapshots."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from text_to_sql_api.application.reviewed_queries import ReviewedQuerySnapshot
from text_to_sql_api.domain import (
    Approval,
    ApprovalStatus,
    CandidateBinding,
    EvidenceBundle,
    EvidenceKind,
    EvidenceReference,
    QueryPlan,
    QueryResultSummary,
    QuerySession,
    QuerySessionState,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationDisposition,
    ValidationReport,
)
from text_to_sql_api.domain.saved_insight import InsightChart


class _Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _BindingPayload(_Payload):
    candidate_fingerprint: str
    source_id: str
    catalog_version: str
    semantic_version: str
    policy_version: str


class _ValidationPayload(_Payload):
    binding: _BindingPayload
    disposition: str
    checks: list[str]
    warnings: list[str]


class _ApprovalPayload(_Payload):
    approval_id: str
    binding: _BindingPayload
    status: str
    granted_at: datetime
    consumed_at: datetime | None


class _SessionPayload(_Payload):
    session_id: str
    workspace_id: str
    state: str
    candidate_revision: int
    candidate_binding: _BindingPayload | None
    validation: _ValidationPayload | None
    approval: _ApprovalPayload | None


class _EvidenceReferencePayload(_Payload):
    reference_id: str
    kind: str
    owner_id: str
    version: str
    excerpt: str
    retrieval_reason: str
    relevance_score: float
    metadata: list[tuple[str, str]]


class _EvidencePayload(_Payload):
    bundle_id: str
    workspace_id: str
    references: list[_EvidenceReferencePayload]


class _PlanPayload(_Payload):
    plan_id: str
    source_id: str
    catalog_version: str
    relation_names: list[str]
    relationship_ids: list[str]
    selected_fields: list[str]
    unresolved_assumptions: list[str]


class _CandidatePayload(_Payload):
    candidate_id: str
    sql: str
    dialect: str
    binding: _BindingPayload
    evidence_bundle_id: str
    query_plan_id: str
    author: str


class _ResultSummaryPayload(_Payload):
    columns: list[str]
    row_count: int = Field(ge=0)
    is_truncated: bool
    display_summary: str
    export_reference: str | None


class _SnapshotPayload(_Payload):
    schema_version: int
    source_id: str
    question: str
    parent_session_id: str | None = None
    requested_model_assistance: bool = False
    resolved_question: str | None = None
    presentation: InsightChart | None = None
    session: _SessionPayload
    evidence: _EvidencePayload | None
    plan: _PlanPayload | None
    candidate: _CandidatePayload | None
    validation: _ValidationPayload | None
    result_summary: _ResultSummaryPayload | None = None


def encode_reviewed_query_snapshot(snapshot: ReviewedQuerySnapshot) -> dict[str, Any]:
    """Encode only durable workflow state; complete result rows are intentionally absent."""

    payload = _SnapshotPayload(
        schema_version=1,
        source_id=snapshot.source_id,
        question=snapshot.question,
        parent_session_id=snapshot.parent_session_id,
        requested_model_assistance=snapshot.requested_model_assistance,
        resolved_question=snapshot.resolved_question,
        presentation=snapshot.presentation,
        session=_encode_session(snapshot.session),
        evidence=_encode_evidence(snapshot.evidence),
        plan=_encode_plan(snapshot.plan),
        candidate=_encode_candidate(snapshot.candidate),
        validation=_encode_validation(snapshot.validation),
        result_summary=_encode_result_summary(snapshot.result_summary),
    )
    return payload.model_dump(mode="json")


def decode_reviewed_query_snapshot(payload: object) -> ReviewedQuerySnapshot:
    """Decode and verify one stored workflow snapshot without reconstructing result rows."""

    try:
        stored = _SnapshotPayload.model_validate(payload)
        if stored.schema_version != 1:
            raise ValueError("Unsupported Query Session snapshot schema version")
        candidate = _decode_candidate(stored.candidate)
        evidence = _decode_evidence(stored.evidence)
        plan = _decode_plan(stored.plan)
        validation = _decode_validation(stored.validation)
        session = _decode_session(stored.session)
        snapshot = ReviewedQuerySnapshot(
            source_id=stored.source_id,
            question=stored.question,
            parent_session_id=stored.parent_session_id,
            requested_model_assistance=stored.requested_model_assistance,
            resolved_question=stored.resolved_question,
            presentation=stored.presentation,
            session=session,
            evidence=evidence,
            plan=plan,
            candidate=candidate,
            validation=validation,
            result=None,
            result_summary=_decode_result_summary(stored.result_summary),
        )
        _verify_snapshot(snapshot)
        return snapshot
    except (ValidationError, ValueError) as error:
        raise RuntimeError("Stored Query Session snapshot is invalid") from error


def _binding_payload(binding: CandidateBinding) -> _BindingPayload:
    return _BindingPayload(
        candidate_fingerprint=binding.candidate_fingerprint,
        source_id=binding.source_id,
        catalog_version=binding.catalog_version,
        semantic_version=binding.semantic_version,
        policy_version=binding.policy_version,
    )


def _decode_binding(payload: _BindingPayload) -> CandidateBinding:
    return CandidateBinding(**payload.model_dump())


def _encode_validation(report: ValidationReport | None) -> _ValidationPayload | None:
    if report is None:
        return None
    return _ValidationPayload(
        binding=_binding_payload(report.binding),
        disposition=report.disposition.value,
        checks=list(report.checks),
        warnings=list(report.warnings),
    )


def _decode_validation(payload: _ValidationPayload | None) -> ValidationReport | None:
    if payload is None:
        return None
    return ValidationReport(
        binding=_decode_binding(payload.binding),
        disposition=ValidationDisposition(payload.disposition),
        checks=tuple(payload.checks),
        warnings=tuple(payload.warnings),
    )


def _encode_approval(approval: Approval | None) -> _ApprovalPayload | None:
    if approval is None:
        return None
    return _ApprovalPayload(
        approval_id=approval.approval_id,
        binding=_binding_payload(approval.binding),
        status=approval.status.value,
        granted_at=approval.granted_at,
        consumed_at=approval.consumed_at,
    )


def _decode_approval(payload: _ApprovalPayload | None) -> Approval | None:
    if payload is None:
        return None
    return Approval(
        approval_id=payload.approval_id,
        binding=_decode_binding(payload.binding),
        status=ApprovalStatus(payload.status),
        granted_at=payload.granted_at,
        consumed_at=payload.consumed_at,
    )


def _encode_session(session: QuerySession) -> _SessionPayload:
    return _SessionPayload(
        session_id=session.session_id,
        workspace_id=session.workspace_id,
        state=session.state.value,
        candidate_revision=session.candidate_revision,
        candidate_binding=(
            _binding_payload(session.candidate_binding)
            if session.candidate_binding is not None
            else None
        ),
        validation=_encode_validation(session.validation),
        approval=_encode_approval(session.approval),
    )


def _decode_session(payload: _SessionPayload) -> QuerySession:
    return QuerySession(
        session_id=payload.session_id,
        workspace_id=payload.workspace_id,
        state=QuerySessionState(payload.state),
        candidate_revision=payload.candidate_revision,
        candidate_binding=(
            _decode_binding(payload.candidate_binding)
            if payload.candidate_binding is not None
            else None
        ),
        validation=_decode_validation(payload.validation),
        approval=_decode_approval(payload.approval),
    )


def _encode_evidence(evidence: EvidenceBundle | None) -> _EvidencePayload | None:
    if evidence is None:
        return None
    return _EvidencePayload(
        bundle_id=evidence.bundle_id,
        workspace_id=evidence.workspace_id,
        references=[
            _EvidenceReferencePayload(
                reference_id=reference.reference_id,
                kind=reference.kind.value,
                owner_id=reference.owner_id,
                version=reference.version,
                excerpt=reference.excerpt,
                retrieval_reason=reference.retrieval_reason,
                relevance_score=reference.relevance_score,
                metadata=list(reference.metadata),
            )
            for reference in evidence.references
        ],
    )


def _decode_evidence(payload: _EvidencePayload | None) -> EvidenceBundle | None:
    if payload is None:
        return None
    return EvidenceBundle(
        bundle_id=payload.bundle_id,
        workspace_id=payload.workspace_id,
        references=tuple(
            EvidenceReference(
                reference_id=reference.reference_id,
                kind=EvidenceKind(reference.kind),
                owner_id=reference.owner_id,
                version=reference.version,
                excerpt=reference.excerpt,
                retrieval_reason=reference.retrieval_reason,
                relevance_score=reference.relevance_score,
                metadata=tuple(reference.metadata),
            )
            for reference in payload.references
        ),
    )


def _encode_plan(plan: QueryPlan | None) -> _PlanPayload | None:
    if plan is None:
        return None
    return _PlanPayload(
        plan_id=plan.plan_id,
        source_id=plan.source_id,
        catalog_version=plan.catalog_version,
        relation_names=list(plan.relation_names),
        relationship_ids=list(plan.relationship_ids),
        selected_fields=list(plan.selected_fields),
        unresolved_assumptions=list(plan.unresolved_assumptions),
    )


def _decode_plan(payload: _PlanPayload | None) -> QueryPlan | None:
    if payload is None:
        return None
    return QueryPlan(
        plan_id=payload.plan_id,
        source_id=payload.source_id,
        catalog_version=payload.catalog_version,
        relation_names=tuple(payload.relation_names),
        relationship_ids=tuple(payload.relationship_ids),
        selected_fields=tuple(payload.selected_fields),
        unresolved_assumptions=tuple(payload.unresolved_assumptions),
    )


def _encode_candidate(candidate: SQLCandidate | None) -> _CandidatePayload | None:
    if candidate is None:
        return None
    return _CandidatePayload(
        candidate_id=candidate.candidate_id,
        sql=candidate.sql,
        dialect=candidate.dialect,
        binding=_binding_payload(candidate.binding),
        evidence_bundle_id=candidate.evidence_bundle_id,
        query_plan_id=candidate.query_plan_id,
        author=candidate.author.value,
    )


def _decode_candidate(payload: _CandidatePayload | None) -> SQLCandidate | None:
    if payload is None:
        return None
    candidate = SQLCandidate.create(
        candidate_id=payload.candidate_id,
        sql=payload.sql,
        dialect=payload.dialect,
        source_id=payload.binding.source_id,
        catalog_version=payload.binding.catalog_version,
        semantic_version=payload.binding.semantic_version,
        policy_version=payload.binding.policy_version,
        evidence_bundle_id=payload.evidence_bundle_id,
        query_plan_id=payload.query_plan_id,
        author=SQLCandidateAuthor(payload.author),
    )
    if candidate.binding != _decode_binding(payload.binding):
        raise ValueError("Stored SQL Candidate fingerprint is invalid")
    return candidate


def _encode_result_summary(
    summary: QueryResultSummary | None,
) -> _ResultSummaryPayload | None:
    if summary is None:
        return None
    return _ResultSummaryPayload(
        columns=list(summary.columns),
        row_count=summary.row_count,
        is_truncated=summary.is_truncated,
        display_summary=summary.display_summary,
        export_reference=summary.export_reference,
    )


def _decode_result_summary(
    payload: _ResultSummaryPayload | None,
) -> QueryResultSummary | None:
    if payload is None:
        return None
    return QueryResultSummary(
        columns=tuple(payload.columns),
        row_count=payload.row_count,
        is_truncated=payload.is_truncated,
        display_summary=payload.display_summary,
        export_reference=payload.export_reference,
    )


def _verify_snapshot(snapshot: ReviewedQuerySnapshot) -> None:
    session = snapshot.session
    if not snapshot.source_id or not snapshot.question:
        raise ValueError("Stored Query Session identity is incomplete")
    if snapshot.evidence is not None and snapshot.evidence.workspace_id != session.workspace_id:
        raise ValueError("Stored evidence belongs to a different workspace")
    if snapshot.candidate is None:
        if any(
            value is not None
            for value in (session.candidate_binding, session.validation, session.approval)
        ):
            raise ValueError("Stored Query Session is missing its SQL Candidate")
        return
    candidate = snapshot.candidate
    if candidate.binding.source_id != snapshot.source_id:
        raise ValueError("Stored SQL Candidate belongs to a different source")
    if session.candidate_binding != candidate.binding:
        raise ValueError("Stored Query Session binding does not match its SQL Candidate")
    if snapshot.validation != session.validation:
        raise ValueError("Stored validation copies disagree")
    if snapshot.validation is not None and snapshot.validation.binding != candidate.binding:
        raise ValueError("Stored validation does not match its SQL Candidate")
    if session.approval is not None and session.approval.binding != candidate.binding:
        raise ValueError("Stored approval does not match its SQL Candidate")
    if snapshot.evidence is None or candidate.evidence_bundle_id != snapshot.evidence.bundle_id:
        raise ValueError("Stored SQL Candidate evidence is missing or mismatched")
    if snapshot.plan is None or candidate.query_plan_id != snapshot.plan.plan_id:
        raise ValueError("Stored SQL Candidate plan is missing or mismatched")


__all__ = ["decode_reviewed_query_snapshot", "encode_reviewed_query_snapshot"]
