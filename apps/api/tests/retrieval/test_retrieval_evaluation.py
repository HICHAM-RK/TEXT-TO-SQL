"""Reproducible Stage 3 required-table recall evaluation."""

from pathlib import Path

import pytest

from text_to_sql_api.domain import CatalogField, CatalogRelation, DataCatalog
from text_to_sql_api.retrieval import (
    DeterministicEmbeddingProvider,
    InMemoryHybridRetrievalStore,
    RetrievalEvaluationError,
    load_retrieval_evaluation_cases,
    render_retrieval_evaluation_report,
    run_retrieval_evaluation,
)
from text_to_sql_api.semantic import load_semantic_package, semantic_package_to_index_records

_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.anyio
async def test_stage_3_retrieval_cases_meet_required_table_recall_gate() -> None:
    package = load_semantic_package(
        _REPOSITORY_ROOT / "semantic",
        catalog=_demo_catalog(),
    )
    store = InMemoryHybridRetrievalStore(DeterministicEmbeddingProvider())
    await store.upsert(semantic_package_to_index_records(package))
    cases = load_retrieval_evaluation_cases(_REPOSITORY_ROOT / "evals/cases/retrieval")

    report = await run_retrieval_evaluation(store, cases)

    assert report.semantic_version == "semantic-v1"
    assert report.case_count == 3
    assert report.retrieved_required_relations == 3
    assert report.total_required_relations == 3
    assert report.required_table_recall == 1.0
    assert all(not case.missing_relations for case in report.cases)
    rendered = render_retrieval_evaluation_report(report)
    assert '"required_table_recall": 1.0' in rendered
    assert '"total_required_relations": 3' in rendered


def test_retrieval_case_loader_rejects_unreviewed_and_mixed_versions(tmp_path: Path) -> None:
    (tmp_path / "one.json").write_text(
        _case_json(case_id="one", review_status="pending", semantic_version="v1"),
        encoding="utf-8",
    )
    with pytest.raises(RetrievalEvaluationError, match="Invalid"):
        load_retrieval_evaluation_cases(tmp_path)

    (tmp_path / "one.json").write_text(
        _case_json(case_id="one", review_status="approved", semantic_version="v1"),
        encoding="utf-8",
    )
    (tmp_path / "two.json").write_text(
        _case_json(case_id="two", review_status="approved", semantic_version="v2"),
        encoding="utf-8",
    )
    with pytest.raises(RetrievalEvaluationError, match="one semantic version"):
        load_retrieval_evaluation_cases(tmp_path)


def _case_json(*, case_id: str, review_status: str, semantic_version: str) -> str:
    return f"""{{
  "id": "{case_id}",
  "review_status": "{review_status}",
  "source_fixture": "data/demo/sales.csv",
  "expected_outcome": "answerable",
  "forbidden_behavior": ["write_statement"],
  "workspace_id": "workspace-1",
  "semantic_version": "{semantic_version}",
  "question": "Revenue by region",
  "required_relations": ["uploaded_data"],
  "retrieval_limit": 5
}}"""


def _demo_catalog() -> DataCatalog:
    return DataCatalog(
        source_id="source-demo",
        version="catalog-v1",
        relations=(
            CatalogRelation(
                name="uploaded_data",
                fields=(
                    CatalogField(name="order_id", data_type="BIGINT", is_nullable=False),
                    CatalogField(name="region", data_type="VARCHAR", is_nullable=True),
                    CatalogField(name="net_revenue", data_type="DOUBLE", is_nullable=True),
                ),
                primary_key=("order_id",),
            ),
        ),
        relationships=(),
        sensitive_fields=frozenset(),
    )
