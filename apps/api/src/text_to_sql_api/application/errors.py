"""Sanitized errors crossing application boundaries."""


class ModelProviderError(RuntimeError):
    """External model-provider work failed without exposing provider payloads."""


class IdempotencyConflictError(RuntimeError):
    """An idempotency key is already bound to a different command."""


class IdempotencyInProgressError(RuntimeError):
    """The original command outcome is still in flight or unknown."""


__all__ = [
    "IdempotencyConflictError",
    "IdempotencyInProgressError",
    "ModelProviderError",
]
