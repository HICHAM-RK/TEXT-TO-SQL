"""Versioned deterministic SQL validation policy."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ValidationPolicy:
    """Reviewed rules applied to one SQL Candidate validation."""

    version: str
    allowed_sensitive_fields: frozenset[str] = frozenset()
    max_estimated_rows: int | None = None
    max_estimated_bytes: int | None = None

    def __post_init__(self) -> None:
        if not self.version:
            raise ValueError("Validation Policy requires a version")
        if self.max_estimated_rows is not None and self.max_estimated_rows < 1:
            raise ValueError("Maximum estimated rows must be positive")
        if self.max_estimated_bytes is not None and self.max_estimated_bytes < 1:
            raise ValueError("Maximum estimated bytes must be positive")


__all__ = ["ValidationPolicy"]
