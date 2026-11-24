"""Immutable SQL validation, approval, and execution authorization values."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from hashlib import sha256

from text_to_sql_api.domain.errors import (
    ApprovalError,
    BindingMismatchError,
    InactiveSourceError,
)


class SQLCandidateAuthor(StrEnum):
    """Actor that created an immutable SQL Candidate."""

    AGENT = "agent"
    USER = "user"


class SourceStatus(StrEnum):
    """Data Source lifecycle status relevant to execution."""

    DRAFT = "draft"
    REVIEWING = "reviewing"
    ACTIVE = "active"
    DISABLED = "disabled"
    DELETED = "deleted"


class ValidationDisposition(StrEnum):
    """Deterministic outcome of validating one SQL Candidate."""

    PASSED = "passed"
    NEEDS_CLARIFICATION = "needs_clarification"
    REJECTED = "rejected"


class ApprovalStatus(StrEnum):
    """Lifecycle status of one exact execution Approval."""

    GRANTED = "granted"
    CONSUMED = "consumed"
    EXPIRED = "expired"
    INVALIDATED = "invalidated"


@dataclass(frozen=True, slots=True)
class CandidateBinding:
    """Exact artifact versions that must agree before execution."""

    candidate_fingerprint: str
    source_id: str
    catalog_version: str
    semantic_version: str
    policy_version: str


@dataclass(frozen=True, slots=True)
class SQLCandidate:
    """One immutable dialect-specific SQL proposal."""

    candidate_id: str
    sql: str
    dialect: str
    binding: CandidateBinding
    evidence_bundle_id: str
    query_plan_id: str
    author: SQLCandidateAuthor

    @classmethod
    def create(
        cls,
        *,
        candidate_id: str,
        sql: str,
        dialect: str,
        source_id: str,
        catalog_version: str,
        semantic_version: str,
        policy_version: str,
        evidence_bundle_id: str,
        query_plan_id: str,
        author: SQLCandidateAuthor,
    ) -> SQLCandidate:
        """Create a candidate whose fingerprint changes for any SQL text edit."""

        fingerprint = sha256(sql.encode("utf-8")).hexdigest()
        return cls(
            candidate_id=candidate_id,
            sql=sql,
            dialect=dialect,
            binding=CandidateBinding(
                candidate_fingerprint=fingerprint,
                source_id=source_id,
                catalog_version=catalog_version,
                semantic_version=semantic_version,
                policy_version=policy_version,
            ),
            evidence_bundle_id=evidence_bundle_id,
            query_plan_id=query_plan_id,
            author=author,
        )


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Deterministic checks bound to one SQL Candidate."""

    binding: CandidateBinding
    disposition: ValidationDisposition
    checks: tuple[str, ...]
    warnings: tuple[str, ...] = ()

    @classmethod
    def passed_for(
        cls,
        candidate: SQLCandidate,
        *,
        checks: tuple[str, ...],
        warnings: tuple[str, ...] = (),
    ) -> ValidationReport:
        """Record a passing report for one exact candidate."""

        return cls(
            binding=candidate.binding,
            disposition=ValidationDisposition.PASSED,
            checks=checks,
            warnings=warnings,
        )

    @classmethod
    def rejected_for(
        cls,
        candidate: SQLCandidate,
        *,
        checks: tuple[str, ...],
        warnings: tuple[str, ...] = (),
    ) -> ValidationReport:
        """Record deterministic rejection for one exact candidate."""

        return cls(
            binding=candidate.binding,
            disposition=ValidationDisposition.REJECTED,
            checks=checks,
            warnings=warnings,
        )


@dataclass(frozen=True, slots=True)
class Approval:
    """Single-use authorization for one exact validated candidate."""

    approval_id: str
    binding: CandidateBinding
    status: ApprovalStatus
    granted_at: datetime
    consumed_at: datetime | None = None

    @classmethod
    def grant(
        cls,
        *,
        approval_id: str,
        candidate: SQLCandidate,
        validation: ValidationReport,
        granted_at: datetime,
    ) -> Approval:
        """Grant approval only for a matching passed Validation Report."""

        if validation.binding != candidate.binding:
            raise BindingMismatchError("Validation Report does not match SQL Candidate")
        if validation.disposition is not ValidationDisposition.PASSED:
            raise ApprovalError("Only a passed Validation Report can be approved")
        return cls(
            approval_id=approval_id,
            binding=candidate.binding,
            status=ApprovalStatus.GRANTED,
            granted_at=granted_at,
        )


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    """Current source and policy versions at the execution boundary."""

    source_id: str
    source_status: SourceStatus
    catalog_version: str
    semantic_version: str
    policy_version: str

    def binding_for(self, candidate: SQLCandidate) -> CandidateBinding:
        """Build the candidate binding expected by this current context."""

        return CandidateBinding(
            candidate_fingerprint=candidate.binding.candidate_fingerprint,
            source_id=self.source_id,
            catalog_version=self.catalog_version,
            semantic_version=self.semantic_version,
            policy_version=self.policy_version,
        )


@dataclass(frozen=True, slots=True)
class ExecutionAuthorization:
    """Proof that one execution attempt consumed one Approval."""

    candidate: SQLCandidate
    approval: Approval


def authorize_execution(
    *,
    context: ExecutionContext,
    candidate: SQLCandidate,
    validation: ValidationReport,
    approval: Approval,
    attempted_at: datetime,
) -> ExecutionAuthorization:
    """Validate all bindings and consume approval before an adapter can execute."""

    if context.source_status is not SourceStatus.ACTIVE:
        raise InactiveSourceError("Only an active Data Source can execute queries")
    if context.binding_for(candidate) != candidate.binding:
        raise BindingMismatchError("Execution context does not match SQL Candidate")
    if validation.binding != candidate.binding:
        raise BindingMismatchError("Validation Report does not match SQL Candidate")
    if validation.disposition is not ValidationDisposition.PASSED:
        raise ApprovalError("SQL Candidate does not have passed validation")
    if approval.binding != candidate.binding:
        raise BindingMismatchError("Approval does not match SQL Candidate")
    if approval.status is not ApprovalStatus.GRANTED:
        raise ApprovalError("Approval is not available for execution")

    consumed_approval = replace(
        approval,
        status=ApprovalStatus.CONSUMED,
        consumed_at=attempted_at,
    )
    return ExecutionAuthorization(candidate=candidate, approval=consumed_approval)
