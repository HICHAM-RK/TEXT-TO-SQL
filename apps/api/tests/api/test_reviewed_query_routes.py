"""HTTP contract tests for the Stage 2 reviewed-query lifecycle."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
from text_to_sql_api.adapters.in_memory_command_claims import InMemoryCommandClaimStore
from text_to_sql_api.adapters.in_memory_execution_claims import InMemoryExecutionClaimStore
from text_to_sql_api.adapters.in_memory_progress import InMemoryProgressEventStore
from text_to_sql_api.adapters.in_memory_results import InMemoryResultStore
from text_to_sql_api.adapters.in_memory_reviewed_queries import (
    InMemoryReviewedQueryRepository,
)
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore
from text_to_sql_api.adapters.sqlglot_validation import SQLGlotValidatorFactory
from text_to_sql_api.api.main import create_app
from text_to_sql_api.application.contracts import QueryLimits
from text_to_sql_api.application.csv_sources import CsvSourceService
from text_to_sql_api.application.reviewed_queries import (
    REVIEWED_POLICY_VERSION,
    ReviewedQueryService,
)
from text_to_sql_api.config import Settings
from text_to_sql_api.domain import ValidationPolicy


@pytest.mark.anyio
async def test_reviewed_query_http_flow_requires_and_consumes_approval(tmp_path: Path) -> None:
    source_service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    query_service = ReviewedQueryService(
        csv_sources=source_service,
        validator_factory=SQLGlotValidatorFactory(
            policy=ValidationPolicy(version=REVIEWED_POLICY_VERSION)
        ),
        audit_store=InMemoryAuditStore(),
        execution_claim_store=InMemoryExecutionClaimStore(),
        progress_event_store=InMemoryProgressEventStore(),
        result_store=InMemoryResultStore(),
        query_repository=InMemoryReviewedQueryRepository(),
        audit_event_id_factory=lambda: uuid4().hex,
        execution_id_factory=lambda: uuid4().hex,
        session_id_factory=lambda: "session-1",
        clock=lambda: datetime(2026, 11, 24, 12, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
        command_claim_store=InMemoryCommandClaimStore(),
    )
    app = create_app(
        Settings(environment="test", csv_max_file_bytes=1024),
        csv_source_service=source_service,
        reviewed_query_service=query_service,
    )
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            upload = await client.post(
                "/api/v1/workspaces/workspace-1/sources/csv",
                content=(
                    b"region,net_revenue\nNorth,1250.00\nSouth,980.50\nNorth,1430.25\nWest,760.00\n"
                ),
                headers={"content-type": "text/csv", "x-filename": "sales.csv"},
            )
            review = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={"workspace_id": "workspace-1", "catalog_version": "catalog-v1"},
            )
            missing_start_idempotency_key = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "What is net revenue by region?",
                },
            )
            started = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "What is net revenue by region?",
                },
                headers={"Idempotency-Key": "start-session-1"},
            )
            started_replay = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "What is net revenue by region?",
                },
                headers={"Idempotency-Key": "start-session-1"},
            )
            start_conflict = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "Show a different analysis",
                },
                headers={"Idempotency-Key": "start-session-1"},
            )
            blocked_edit = await client.post(
                "/api/v1/query-sessions/session-1/sql-candidates",
                json={
                    "workspace_id": "workspace-1",
                    "sql": "DELETE FROM uploaded_data",
                },
                headers={"Idempotency-Key": "revise-session-1-blocked"},
            )
            missing_revision_idempotency_key = await client.post(
                "/api/v1/query-sessions/session-1/sql-candidates",
                json={
                    "workspace_id": "workspace-1",
                    "sql": started.json()["candidate"]["sql"],
                },
            )
            safe_edit = await client.post(
                "/api/v1/query-sessions/session-1/sql-candidates",
                json={
                    "workspace_id": "workspace-1",
                    "sql": started.json()["candidate"]["sql"],
                },
                headers={"Idempotency-Key": "revise-session-1-safe"},
            )
            safe_edit_replay = await client.post(
                "/api/v1/query-sessions/session-1/sql-candidates",
                json={
                    "workspace_id": "workspace-1",
                    "sql": started.json()["candidate"]["sql"],
                },
                headers={"Idempotency-Key": "revise-session-1-safe"},
            )
            missing_idempotency_key = await client.post(
                "/api/v1/query-sessions/session-1/executions",
                json={"workspace_id": "workspace-1"},
            )
            before_approval = await client.post(
                "/api/v1/query-sessions/session-1/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "before-approval"},
            )
            export_before_execution = await client.get(
                "/api/v1/query-sessions/session-1/export.csv",
                params={"workspace_id": "workspace-1"},
            )
            approval = await client.post(
                "/api/v1/query-sessions/session-1/approvals",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "approve-session-1"},
            )
            missing_approval_idempotency_key = await client.post(
                "/api/v1/query-sessions/session-1/approvals",
                json={"workspace_id": "workspace-1"},
            )
            approval_replay = await client.post(
                "/api/v1/query-sessions/session-1/approvals",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "approve-session-1"},
            )
            execution = await client.post(
                "/api/v1/query-sessions/session-1/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "run-session-1"},
            )
            first_result_page = await client.get(
                "/api/v1/query-sessions/session-1/results",
                params={"workspace_id": "workspace-1", "offset": 0, "limit": 2},
            )
            second_result_page = await client.get(
                "/api/v1/query-sessions/session-1/results",
                params={"workspace_id": "workspace-1", "offset": 2, "limit": 2},
            )
            cross_workspace_result_page = await client.get(
                "/api/v1/query-sessions/session-1/results",
                params={"workspace_id": "workspace-2", "offset": 0, "limit": 2},
            )
            current = await client.get(
                "/api/v1/query-sessions/session-1",
                params={"workspace_id": "workspace-1"},
            )
            export = await client.get(
                "/api/v1/query-sessions/session-1/export.csv",
                params={"workspace_id": "workspace-1"},
            )
            idempotent_replay = await client.post(
                "/api/v1/query-sessions/session-1/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "run-session-1"},
            )
            replay = await client.post(
                "/api/v1/query-sessions/session-1/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "run-session-1-again"},
            )
            events = await client.get(
                "/api/v1/query-sessions/session-1/events",
                params={"workspace_id": "workspace-1", "follow": "false"},
            )
            resumed_events = await client.get(
                "/api/v1/query-sessions/session-1/events",
                params={"workspace_id": "workspace-1", "follow": "false"},
                headers={"Last-Event-ID": "1"},
            )
            cross_workspace_events = await client.get(
                "/api/v1/query-sessions/session-1/events",
                params={"workspace_id": "workspace-2", "follow": "false"},
            )
            invalid_cursor = await client.get(
                "/api/v1/query-sessions/session-1/events",
                params={"workspace_id": "workspace-1", "follow": "false"},
                headers={"Last-Event-ID": "not-an-event"},
            )
            feedback = await client.post(
                "/api/v1/query-sessions/session-1/feedback",
                json={
                    "workspace_id": "workspace-1",
                    "rating": "needs_correction",
                    "corrected_meaning": "Use recognized revenue after refunds",
                    "corrected_sql": (
                        "SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region"
                    ),
                },
                headers={"Idempotency-Key": "feedback-session-1"},
            )
            feedback_replay = await client.post(
                "/api/v1/query-sessions/session-1/feedback",
                json={
                    "workspace_id": "workspace-1",
                    "rating": "needs_correction",
                    "corrected_meaning": "Use recognized revenue after refunds",
                    "corrected_sql": (
                        "SELECT region, SUM(net_revenue) FROM uploaded_data GROUP BY region"
                    ),
                },
                headers={"Idempotency-Key": "feedback-session-1"},
            )
            pending_reviews = await client.get("/api/v1/workspaces/workspace-1/review-candidates")
            cross_workspace_reviews = await client.get(
                "/api/v1/workspaces/workspace-2/review-candidates"
            )
    finally:
        await source_service.close()

    assert upload.status_code == 201
    assert review.status_code == 200
    assert missing_start_idempotency_key.status_code == 422
    assert started.status_code == 201
    assert started_replay.status_code == 201
    assert started_replay.json() == started.json()
    assert start_conflict.status_code == 409
    started_payload = started.json()
    assert started_payload["session"]["state"] == "awaiting_approval"
    assert started_payload["validation"] == {
        "disposition": "passed",
        "checks": [
            "policy_version",
            "plan_binding",
            "source_capabilities",
            "single_read_statement",
            "complete_classification",
            "function_policy",
            "catalog_grounding",
            "join_policy",
            "source_explain",
            "resource_policy",
        ],
        "warnings": [],
    }
    assert blocked_edit.status_code == 200
    assert missing_revision_idempotency_key.status_code == 422
    assert blocked_edit.json()["session"]["state"] == "blocked"
    assert blocked_edit.json()["session"]["candidate_revision"] == 2
    assert blocked_edit.json()["validation"]["disposition"] == "rejected"
    assert blocked_edit.json()["approval"] is None
    assert safe_edit.status_code == 200
    assert safe_edit_replay.status_code == 200
    assert safe_edit_replay.json() == safe_edit.json()
    assert safe_edit.json()["session"]["state"] == "awaiting_approval"
    assert safe_edit.json()["session"]["candidate_revision"] == 3
    assert safe_edit.json()["approval"] is None
    assert missing_idempotency_key.status_code == 422
    assert started_payload["candidate"]["sql"].startswith("SELECT\n")
    assert started_payload["approval"] is None
    assert before_approval.status_code == 409
    assert export_before_execution.status_code == 409
    assert approval.status_code == 200
    assert missing_approval_idempotency_key.status_code == 422
    assert approval_replay.status_code == 200
    assert approval_replay.json() == approval.json()
    assert approval.json()["approval"]["approval_id"] == "session-1-approval-3"
    assert approval.json()["approval"]["status"] == "granted"
    assert execution.status_code == 200
    assert execution.json()["session"]["state"] == "succeeded"
    assert execution.json()["approval"]["status"] == "consumed"
    assert execution.json()["result"] == {
        "columns": ["region", "net_revenue"],
        "rows": [
            ["North", 2680.25],
            ["South", 980.5],
            ["West", 760.0],
        ],
        "is_truncated": False,
    }
    assert execution.json()["result_summary"] == {
        "columns": ["region", "net_revenue"],
        "row_count": 3,
        "is_truncated": False,
        "display_summary": "Returned 3 rows across 2 columns",
        "export_reference": None,
    }
    assert first_result_page.status_code == 200
    assert first_result_page.json() == {
        "columns": ["region", "net_revenue"],
        "rows": [["North", 2680.25], ["South", 980.5]],
        "offset": 0,
        "returned_count": 2,
        "total_row_count": 3,
        "has_more": True,
    }
    assert second_result_page.status_code == 200
    assert second_result_page.json() == {
        "columns": ["region", "net_revenue"],
        "rows": [["West", 760.0]],
        "offset": 2,
        "returned_count": 1,
        "total_row_count": 3,
        "has_more": False,
    }
    assert cross_workspace_result_page.status_code == 404
    assert current.status_code == 200
    assert current.json() == execution.json()
    assert idempotent_replay.status_code == 200
    assert idempotent_replay.json() == execution.json()
    assert replay.status_code == 409
    assert events.status_code == 200
    assert events.headers["content-type"].startswith("text/event-stream")
    assert events.headers["cache-control"] == "no-cache, no-store"
    assert "id: 1\nevent: progress\n" in events.text
    assert '"stage":"understand"' in events.text
    assert '"stage":"execute"' in events.text
    assert '"status":"completed"' in events.text
    assert '"rows"' not in events.text
    assert "1250.00" not in events.text
    assert resumed_events.status_code == 200
    assert "id: 1\n" not in resumed_events.text
    assert "id: 2\n" in resumed_events.text
    assert cross_workspace_events.status_code == 404
    assert invalid_cursor.status_code == 400
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert export.headers["content-disposition"] == 'attachment; filename="query-result.csv"'
    assert export.content.startswith(b"\xef\xbb\xbfregion,net_revenue\r\n")
    assert b"North,2680.25\r\n" in export.content
    assert feedback.status_code == 201
    feedback_payload = feedback.json()
    assert feedback_payload["feedback"]["rating"] == "needs_correction"
    assert feedback_payload["feedback"]["session_id"] == "session-1"
    assert feedback_payload["review_candidate"]["status"] == "pending"
    assert feedback_payload["review_candidate"]["corrected_meaning"] == (
        "Use recognized revenue after refunds"
    )
    assert feedback_replay.status_code == 201
    assert feedback_replay.json() == feedback_payload
    assert pending_reviews.status_code == 200
    assert pending_reviews.json() == [feedback_payload["review_candidate"]]
    assert cross_workspace_reviews.status_code == 200
    assert cross_workspace_reviews.json() == []


@pytest.mark.anyio
async def test_table_preview_is_fixed_scoped_and_approval_bound(tmp_path: Path) -> None:
    app = create_app(Settings(environment="test", csv_upload_root=tmp_path))
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test/api/v1/") as client,
    ):
        upload = await client.post(
            "workspaces/local/sources/csv",
            content=b"code,region,amount,year,internal\n1,North,21,2025,private\n",
            headers={"content-type": "text/csv", "x-filename": "orders.csv"},
        )
        data = upload.json()
        source = "sources/" + data["source"]["source_id"]
        await client.post(
            source + "/catalog/review",
            json={"workspace_id": "local", "catalog_version": data["catalog"]["version"]},
        )
        command = {"workspace_id": "local", "relation": "uploaded_data"}
        url = source + "/catalog/preview"
        foreign = await client.post(
            url, json={**command, "workspace_id": "other"}, headers={"Idempotency-Key": "other"}
        )
        assert foreign.status_code == 404
        invalid = await client.post(
            url,
            json={**command, "relation": "uploaded_data; DROP TABLE x"},
            headers={"Idempotency-Key": "unknown"},
        )
        assert invalid.json()["session"]["state"] == "abstained"
        prepared = await client.post(url, json=command, headers={"Idempotency-Key": "review"})
        assert prepared.status_code == 201
        assert prepared.json()["session"]["state"] == "awaiting_approval"
        assert "internal" not in prepared.json()["candidate"]["sql"]
        assert "North" not in prepared.text
        session = "query-sessions/" + prepared.json()["session"]["session_id"]
        change = await client.post(
            session + "/sql-candidates",
            json={"workspace_id": "local", "sql": "SELECT region FROM uploaded_data"},
            headers={"Idempotency-Key": "edit"},
        )
        assert change.status_code == 409
        early = await client.post(
            session + "/executions",
            json={"workspace_id": "local"},
            headers={"Idempotency-Key": "early"},
        )
        assert early.status_code == 409
