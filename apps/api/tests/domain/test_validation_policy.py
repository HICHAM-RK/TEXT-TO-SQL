"""Validation Policy invariant tests."""

import pytest

from text_to_sql_api.domain import ValidationPolicy


@pytest.mark.parametrize(
    ("version", "max_estimated_rows", "max_estimated_bytes"),
    [
        ("", None, None),
        ("policy-v1", 0, None),
        ("policy-v1", None, 0),
    ],
)
def test_validation_policy_requires_a_version_and_positive_limits(
    version: str,
    max_estimated_rows: int | None,
    max_estimated_bytes: int | None,
) -> None:
    with pytest.raises(ValueError):
        ValidationPolicy(
            version=version,
            max_estimated_rows=max_estimated_rows,
            max_estimated_bytes=max_estimated_bytes,
        )
