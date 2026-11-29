"""Stable domain error types."""


class DomainError(Exception):
    """Base class for deterministic business-rule failures."""


class InvalidTransitionError(DomainError):
    """Raised when a Query Session state transition is not allowed."""


class BindingMismatchError(DomainError):
    """Raised when immutable execution artifacts do not share one binding."""


class ApprovalError(DomainError):
    """Raised when approval cannot be granted or consumed."""


class InactiveSourceError(DomainError):
    """Raised when execution is requested for a non-active Data Source."""


class ExecutionAttemptFailedError(DomainError):
    """A source attempt failed after receiving a durable execution identity."""

    def __init__(self, message: str, *, execution_id: str) -> None:
        super().__init__(message)
        self.execution_id = execution_id


class CatalogMismatchError(DomainError):
    """Raised when a Query Plan does not match its bound Data Catalog."""


class UnapprovedRelationshipError(DomainError):
    """Raised when a Query Plan uses a relationship absent from its catalog."""


class SensitiveFieldError(DomainError):
    """Raised when a Query Plan lacks permission for a sensitive field."""


class UnresolvedAssumptionError(DomainError):
    """Raised when a material assumption still requires clarification."""


class DuplicateAuditEventError(DomainError):
    """Raised when an Audit Record already contains an event identifier."""


class OutOfOrderAuditEventError(DomainError):
    """Raised when an Audit Event predates the latest recorded event."""


class AuditSessionMismatchError(DomainError):
    """Raised when an Audit Event belongs to a different Query Session."""


class AuditWorkspaceMismatchError(DomainError):
    """Raised when an Audit Event belongs to a different workspace."""
