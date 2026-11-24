"""Query Session lifecycle aggregate."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from text_to_sql_api.domain.authorization import (
    Approval,
    ApprovalStatus,
    CandidateBinding,
    ExecutionAuthorization,
    SQLCandidate,
    ValidationDisposition,
    ValidationReport,
)
from text_to_sql_api.domain.errors import BindingMismatchError, InvalidTransitionError


class QuerySessionState(StrEnum):
    """User-visible states in the fixed query workflow."""

    RECEIVED = "received"
    UNDERSTANDING = "understanding"
    NEEDS_CLARIFICATION = "needs_clarification"
    RETRIEVING = "retrieving"
    PLANNING = "planning"
    VALIDATING = "validating"
    BLOCKED = "blocked"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ABSTAINED = "abstained"


_ALLOWED_TRANSITIONS: dict[QuerySessionState, frozenset[QuerySessionState]] = {
    QuerySessionState.RECEIVED: frozenset({QuerySessionState.UNDERSTANDING}),
    QuerySessionState.UNDERSTANDING: frozenset(
        {
            QuerySessionState.NEEDS_CLARIFICATION,
            QuerySessionState.RETRIEVING,
            QuerySessionState.ABSTAINED,
        }
    ),
    QuerySessionState.NEEDS_CLARIFICATION: frozenset({QuerySessionState.UNDERSTANDING}),
    QuerySessionState.RETRIEVING: frozenset(
        {
            QuerySessionState.NEEDS_CLARIFICATION,
            QuerySessionState.PLANNING,
            QuerySessionState.ABSTAINED,
        }
    ),
    QuerySessionState.PLANNING: frozenset(
        {
            QuerySessionState.NEEDS_CLARIFICATION,
            QuerySessionState.VALIDATING,
            QuerySessionState.ABSTAINED,
        }
    ),
    QuerySessionState.VALIDATING: frozenset(
        {
            QuerySessionState.NEEDS_CLARIFICATION,
            QuerySessionState.BLOCKED,
            QuerySessionState.AWAITING_APPROVAL,
            QuerySessionState.ABSTAINED,
        }
    ),
    QuerySessionState.AWAITING_APPROVAL: frozenset(),
    QuerySessionState.EXECUTING: frozenset({QuerySessionState.SUCCEEDED, QuerySessionState.FAILED}),
    QuerySessionState.BLOCKED: frozenset(),
    QuerySessionState.SUCCEEDED: frozenset(),
    QuerySessionState.FAILED: frozenset(),
    QuerySessionState.ABSTAINED: frozenset(),
}

_CANDIDATE_READY_STATES = frozenset(
    {
        QuerySessionState.PLANNING,
        QuerySessionState.VALIDATING,
        QuerySessionState.AWAITING_APPROVAL,
        QuerySessionState.BLOCKED,
        QuerySessionState.SUCCEEDED,
        QuerySessionState.FAILED,
        QuerySessionState.ABSTAINED,
    }
)


@dataclass(frozen=True, slots=True)
class QuerySession:
    """Immutable lifecycle state for one user question."""

    session_id: str
    workspace_id: str
    state: QuerySessionState
    candidate_revision: int
    candidate_binding: CandidateBinding | None = None
    validation: ValidationReport | None = None
    approval: Approval | None = None

    @classmethod
    def create(cls, *, session_id: str, workspace_id: str) -> QuerySession:
        """Create a newly received Query Session."""

        return cls(
            session_id=session_id,
            workspace_id=workspace_id,
            state=QuerySessionState.RECEIVED,
            candidate_revision=0,
        )

    def transition_to(self, next_state: QuerySessionState) -> QuerySession:
        """Return the next valid lifecycle state or fail deterministically."""

        if next_state not in _ALLOWED_TRANSITIONS[self.state]:
            message = f"Cannot transition Query Session from {self.state} to {next_state}"
            raise InvalidTransitionError(message)
        return replace(self, state=next_state)

    def prepare_candidate(self, candidate: SQLCandidate) -> QuerySession:
        """Start a candidate revision and discard stale validation and approval."""

        if self.state not in _CANDIDATE_READY_STATES:
            raise InvalidTransitionError(
                f"Query Session in {self.state} cannot accept a SQL Candidate"
            )
        return replace(
            self,
            state=QuerySessionState.VALIDATING,
            candidate_revision=self.candidate_revision + 1,
            candidate_binding=candidate.binding,
            validation=None,
            approval=None,
        )

    def record_validation(self, validation: ValidationReport) -> QuerySession:
        """Attach validation to the current revision and derive its next state."""

        if self.state is not QuerySessionState.VALIDATING or self.candidate_binding is None:
            raise InvalidTransitionError("Query Session is not validating a SQL Candidate")
        if validation.binding != self.candidate_binding:
            raise BindingMismatchError("Validation Report does not match current SQL Candidate")

        next_state = {
            ValidationDisposition.PASSED: QuerySessionState.AWAITING_APPROVAL,
            ValidationDisposition.NEEDS_CLARIFICATION: QuerySessionState.NEEDS_CLARIFICATION,
            ValidationDisposition.REJECTED: QuerySessionState.BLOCKED,
        }[validation.disposition]
        return replace(self, state=next_state, validation=validation, approval=None)

    def record_approval(self, approval: Approval) -> QuerySession:
        """Attach a granted Approval to the exact current candidate revision."""

        if self.state is not QuerySessionState.AWAITING_APPROVAL:
            raise InvalidTransitionError("Query Session is not awaiting Approval")
        if approval.binding != self.candidate_binding:
            raise BindingMismatchError("Approval does not match current SQL Candidate")
        if approval.status is not ApprovalStatus.GRANTED:
            raise InvalidTransitionError("Only a granted Approval can be recorded")
        return replace(self, approval=approval)

    def begin_execution(self, authorization: ExecutionAuthorization) -> QuerySession:
        """Enter execution only through a matching consumed authorization."""

        if self.state is not QuerySessionState.AWAITING_APPROVAL or self.approval is None:
            raise InvalidTransitionError("Query Session is not ready for execution")
        if authorization.candidate.binding != self.candidate_binding:
            raise BindingMismatchError("Execution Authorization does not match current candidate")
        if authorization.approval.approval_id != self.approval.approval_id:
            raise BindingMismatchError("Execution Authorization uses a different Approval")
        if authorization.approval.status is not ApprovalStatus.CONSUMED:
            raise InvalidTransitionError("Execution Authorization has not consumed its Approval")
        return replace(
            self,
            state=QuerySessionState.EXECUTING,
            approval=authorization.approval,
        )
