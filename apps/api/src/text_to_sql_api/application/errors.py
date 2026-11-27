"""Sanitized errors crossing application boundaries."""


class ModelProviderError(RuntimeError):
    """External model-provider work failed without exposing provider payloads."""


__all__ = ["ModelProviderError"]
