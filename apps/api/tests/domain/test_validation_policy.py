"""Validation Policy invariant tests."""

import pytest

from text_to_sql_api.domain import ValidationPolicy


@pytest.mark.parametrize(
    (
        "version",
        "max_estimated_rows",
        "max_estimated_bytes",
        "explain_timeout_seconds",
    ),
    [
        ("", None, None, 5.0),
        ("policy-v1", 0, None, 5.0),
        ("policy-v1", None, 0, 5.0),
        ("policy-v1", None, None, 0.0),
    ],
)
def test_validation_policy_requires_a_version_and_positive_limits(
    version: str,
    max_estimated_rows: int | None,
    max_estimated_bytes: int | None,
    explain_timeout_seconds: float,
) -> None:
    with pytest.raises(ValueError):
        ValidationPolicy(
            version=version,
            max_estimated_rows=max_estimated_rows,
            max_estimated_bytes=max_estimated_bytes,
            explain_timeout_seconds=explain_timeout_seconds,
        )
