"""Sanitized errors crossing application boundaries."""


class ModelProviderError(RuntimeError):
    """External model-provider work failed without exposing provider payloads."""


class IdempotencyConflictError(RuntimeError):
    """An idempotency key is already bound to a different command."""


class IdempotencyInProgressError(RuntimeError):
    """The original command outcome is still in flight or unknown."""


class ConcurrentSessionUpdateError(RuntimeError):
    """A Query Session changed after the caller read its version."""


class ConcurrentSourceUpdateError(RuntimeError):
    """A Data Source changed after the caller read its version."""


class FeedbackIdempotencyConflictError(RuntimeError):
    """A feedback idempotency key is bound to a different submission."""


__all__ = [
    "ConcurrentSessionUpdateError",
    "ConcurrentSourceUpdateError",
    "FeedbackIdempotencyConflictError",
    "IdempotencyConflictError",
    "IdempotencyInProgressError",
    "ModelProviderError",
]
