"""Versioned deterministic SQL validation policy."""

from dataclasses import dataclass

DEFAULT_ALLOWED_SQL_FUNCTIONS = frozenset(
    {
        "abs",
        "and",
        "avg",
        "case",
        "cast",
        "coalesce",
        "concat",
        "count",
        "current_date",
        "date_trunc",
        "extract",
        "greatest",
        "if",
        "least",
        "lower",
        "max",
        "min",
        "nullif",
        "or",
        "round",
        "row_number",
        "sum",
        "upper",
    }
)


@dataclass(frozen=True, slots=True)
class ValidationPolicy:
    """Reviewed rules applied to one SQL Candidate validation."""

    version: str
    allowed_sensitive_fields: frozenset[str] = frozenset()
    allowed_functions: frozenset[str] = DEFAULT_ALLOWED_SQL_FUNCTIONS
    max_estimated_rows: int | None = None
    max_estimated_bytes: int | None = None
    explain_timeout_seconds: float = 5.0

    def __post_init__(self) -> None:
        if not self.version:
            raise ValueError("Validation Policy requires a version")
        if self.max_estimated_rows is not None and self.max_estimated_rows < 1:
            raise ValueError("Maximum estimated rows must be positive")
        if self.max_estimated_bytes is not None and self.max_estimated_bytes < 1:
            raise ValueError("Maximum estimated bytes must be positive")
        if self.explain_timeout_seconds <= 0:
            raise ValueError("Explain timeout must be positive")


__all__ = ["DEFAULT_ALLOWED_SQL_FUNCTIONS", "ValidationPolicy"]
