"""Contracts for row-free Query Session persistence."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from text_to_sql_api.adapters.in_memory_reviewed_queries import (
    InMemoryReviewedQueryRepository,
)
from text_to_sql_api.adapters.reviewed_query_codec import (
    decode_reviewed_query_snapshot,
    encode_reviewed_query_snapshot,
)
from text_to_sql_api.application.contracts import QueryResult
from text_to_sql_api.application.errors import ConcurrentSessionUpdateError
from text_to_sql_api.application.reviewed_queries import ReviewedQuerySnapshot
from text_to_sql_api.domain import (
    Approval,
    ApprovalStatus,
    EvidenceBundle,
    EvidenceKind,
    EvidenceReference,
    QueryPlan,
    QuerySession,
    QuerySessionState,
    SQLCandidate,
    SQLCandidateAuthor,
    ValidationReport,
)


def reviewed_snapshot() -> ReviewedQuerySnapshot:
    candidate = SQLCandidate.create(
        candidate_id="candidate-1",
        sql="SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region",
        dialect="duckdb",
        source_id="source-1",
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        evidence_bundle_id="evidence-1",
        query_plan_id="plan-1",
        author=SQLCandidateAuthor.USER,
    )
    validation = ValidationReport.passed_for(candidate, checks=("read_only", "bounded"))
    granted = Approval.grant(
        approval_id="approval-1",
        candidate=candidate,
        validation=validation,
        granted_at=datetime(2026, 11, 28, 13, tzinfo=UTC),
    )
    approval = replace(
        granted,
        status=ApprovalStatus.CONSUMED,
        consumed_at=datetime(2026, 11, 28, 13, 1, tzinfo=UTC),
    )
    return ReviewedQuerySnapshot(
        source_id="source-1",
        question="What is net revenue by region?",
        session=QuerySession(
            session_id="session-1",
            workspace_id="workspace-1",
            state=QuerySessionState.SUCCEEDED,
            candidate_revision=1,
            candidate_binding=candidate.binding,
            validation=validation,
            approval=approval,
        ),
        evidence=EvidenceBundle(
            bundle_id="evidence-1",
            workspace_id="workspace-1",
            references=(
                EvidenceReference(
                    reference_id="catalog-ref",
                    kind=EvidenceKind.CATALOG,
                    owner_id="source-1",
                    version="catalog-v1",
                    excerpt="uploaded_data(region, net_revenue)",
                    retrieval_reason="Ground the query plan",
                    relevance_score=1.0,
                    metadata=(("scope", "approved"),),
                ),
            ),
        ),
        plan=QueryPlan(
            plan_id="plan-1",
            source_id="source-1",
            catalog_version="catalog-v1",
            relation_names=("uploaded_data",),
            relationship_ids=(),
            selected_fields=("uploaded_data.region", "uploaded_data.net_revenue"),
            unresolved_assumptions=(),
        ),
        candidate=candidate,
        validation=validation,
        result=QueryResult(
            columns=("region", "net_revenue"),
            rows=(("PRIVATE-ROW-SENTINEL", 1250),),
            is_truncated=False,
        ),
    )


def test_snapshot_codec_round_trips_workflow_state_without_result_rows() -> None:
    snapshot = reviewed_snapshot()

    payload = encode_reviewed_query_snapshot(snapshot)
    restored = decode_reviewed_query_snapshot(payload)

    assert "result" not in payload
    assert "PRIVATE-ROW-SENTINEL" not in json.dumps(payload)
    assert restored == replace(snapshot, result=None)


def test_snapshot_codec_rejects_tampered_candidate_fingerprint() -> None:
    payload = encode_reviewed_query_snapshot(reviewed_snapshot())
    candidate = payload["candidate"]
    assert isinstance(candidate, dict)
    binding = candidate["binding"]
    assert isinstance(binding, dict)
    binding["candidate_fingerprint"] = "0" * 64

    with pytest.raises(RuntimeError, match="snapshot is invalid"):
        decode_reviewed_query_snapshot(payload)


@pytest.mark.anyio
async def test_in_memory_repository_is_workspace_scoped_row_free_and_optimistic() -> None:
    repository = InMemoryReviewedQueryRepository()
    snapshot = reviewed_snapshot()
    now = datetime(2026, 11, 28, 13, tzinfo=UTC)

    created = await repository.create(snapshot, created_at=now)
    saved = await repository.save(snapshot, expected_version=created.version, updated_at=now)

    assert created.version == 1
    assert created.snapshot.result is None
    assert saved.version == 2
    assert await repository.get(workspace_id="workspace-2", session_id="session-1") is None
    with pytest.raises(ConcurrentSessionUpdateError, match="concurrently"):
        await repository.save(snapshot, expected_version=1, updated_at=now)
