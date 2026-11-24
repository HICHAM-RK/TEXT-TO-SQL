"""Smoke validation for versioned evaluation case manifests."""

import json
from pathlib import Path
from typing import Any

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CASES_ROOT = REPOSITORY_ROOT / "evals" / "cases"
REQUIRED_FIELDS = {
    "id",
    "source_fixture",
    "question",
    "review_status",
    "expected_outcome",
    "required_relations",
    "forbidden_behavior",
}


@pytest.mark.eval_smoke
def test_evaluation_case_manifests_are_well_formed() -> None:
    case_paths = sorted(CASES_ROOT.rglob("*.json"))
    assert case_paths, "At least one evaluation case is required"

    seen_ids: set[str] = set()
    for case_path in case_paths:
        case = _read_case(case_path)
        assert case.keys() >= REQUIRED_FIELDS, f"Missing fields in {case_path}"

        case_id = case["id"]
        assert isinstance(case_id, str) and case_id
        assert case_id not in seen_ids, f"Duplicate evaluation case id: {case_id}"
        seen_ids.add(case_id)

        fixture_path = REPOSITORY_ROOT / str(case["source_fixture"])
        assert fixture_path.is_file(), f"Missing fixture for {case_id}: {fixture_path}"
        assert case["expected_outcome"] in {"answerable", "clarify", "abstain", "reject"}
        assert case["review_status"] == "approved"
        assert isinstance(case["required_relations"], list)
        assert isinstance(case["forbidden_behavior"], list)


def _read_case(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as case_file:
        value: object = json.load(case_file)

    assert isinstance(value, dict), f"Evaluation case must be an object: {path}"
    return value
