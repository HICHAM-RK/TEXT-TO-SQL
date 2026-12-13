"""HTTP contract tests for CSV source onboarding."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.in_memory_audit import InMemoryAuditStore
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
async def test_browser_preflight_allows_csv_filename_header() -> None:
    app = create_app(Settings(environment="test"))
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.options(
            "/api/v1/workspaces/workspace-1/sources/csv",
            headers={
                "origin": "http://localhost:5173",
                "access-control-request-method": "POST",
                "access-control-request-headers": "content-type,x-filename",
            },
        )

    assert response.status_code == 200
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-filename" in allowed_headers


@pytest.mark.anyio
async def test_upload_csv_returns_only_reviewable_catalog_metadata(tmp_path: Path) -> None:
    audit_store = InMemoryAuditStore()
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=1024,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
        audit_store=audit_store,
        audit_event_id_factory=lambda: "event-1",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )
    app = create_app(
        Settings(environment="test", csv_max_file_bytes=1024),
        csv_source_service=service,
    )
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/workspaces/workspace-1/sources/csv",
                content=b"region,net_revenue\nNorth,1250.00\nSouth,980.50\n",
                headers={
                    "content-type": "text/csv",
                    "x-filename": "sales.csv",
                },
            )
            catalog_url = "/api/v1/sources/source-1/catalog?workspace_id=workspace-1"
            assert (await client.get(catalog_url)).status_code == 409
            review_response = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-1",
                    "catalog_version": "catalog-v1",
                },
            )
            verified = await client.get(catalog_url)
            assert verified.status_code == 200
            assert verified.json() == review_response.json()
            assert (
                await client.get(catalog_url.replace("workspace-1", "other"))
            ).status_code == 404
            repeated_review_response = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-1",
                    "catalog_version": "catalog-v1",
                },
            )
            cross_workspace_response = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-2",
                    "catalog_version": "catalog-v1",
                },
            )
            stale_catalog_response = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-1",
                    "catalog_version": "catalog-v2",
                },
            )
            cross_workspace_deletion = await client.post(
                "/api/v1/sources/source-1/deletion",
                json={"workspace_id": "workspace-2"},
            )
            deletion = await client.post(
                "/api/v1/sources/source-1/deletion",
                json={"workspace_id": "workspace-1"},
            )
            assert (await client.get(catalog_url)).status_code == 404
            repeated_deletion = await client.post(
                "/api/v1/sources/source-1/deletion",
                json={"workspace_id": "workspace-1"},
            )
    finally:
        await service.close()

    assert response.status_code == 201
    assert response.json() == {
        "source": {
            "source_id": "source-1",
            "workspace_id": "workspace-1",
            "kind": "csv",
            "dialect": "duckdb",
            "status": "reviewing",
        },
        "catalog": {
            "version": "catalog-v1",
            "relations": [
                {
                    "name": "uploaded_data",
                    "fields": [
                        {
                            "name": "region",
                            "data_type": "VARCHAR",
                            "is_nullable": True,
                        },
                        {
                            "name": "net_revenue",
                            "data_type": "DOUBLE",
                            "is_nullable": True,
                        },
                    ],
                }
            ],
            "relationship_count": 0,
            "relationship_ids": [],
        },
        "upload": {
            "upload_id": "upload-1",
            "original_name": "sales.csv",
            "size_bytes": 46,
        },
        "files": [
            {
                "relation_name": "uploaded_data",
                "table_id": "upload-1",
                "row_count": 2,
                "delimiter": ",",
                "input_encoding": "utf-8",
                "upload_id": "upload-1",
                "original_name": "sales.csv",
                "size_bytes": 46,
            }
        ],
        "relationship_proposals": [],
    }
    payload = response.text
    assert "North" not in payload
    assert str(tmp_path) not in payload
    assert review_response.status_code == 200
    assert review_response.json()["source"] == {
        "source_id": "source-1",
        "workspace_id": "workspace-1",
        "kind": "csv",
        "dialect": "duckdb",
        "status": "active",
    }
    assert repeated_review_response.status_code == 200
    assert cross_workspace_response.status_code == 404
    assert stale_catalog_response.status_code == 409
    assert cross_workspace_deletion.status_code == 404
    assert deletion.status_code == 200
    assert deletion.json() == {
        "source_id": "source-1",
        "status": "deleted",
        "audit_event_id": "event-1",
    }
    assert repeated_deletion.status_code == 404
    assert list((tmp_path / "uploads").rglob("*.csv")) == []
    audit = await audit_store.read(
        workspace_id="workspace-1",
        session_id="source:source-1",
    )
    assert len(audit.events) == 1
    assert audit.events[0].status == "deleted"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("workspace_id", "content", "content_type", "max_file_bytes", "expected_status"),
    [
        ("workspace-1", b"value\n123456789\n", "text/csv", 8, 413),
        ("workspace-1", b"left,right\nonly-one\n", "text/csv", 1024, 422),
        ("workspace-1", b"value\n1\n", "application/json", 1024, 422),
        ("invalid!workspace", b"value\n1\n", "text/csv", 1024, 422),
    ],
)
async def test_invalid_uploads_fail_without_retaining_csv_files(
    tmp_path: Path,
    workspace_id: str,
    content: bytes,
    content_type: str,
    max_file_bytes: int,
    expected_status: int,
) -> None:
    upload_root = tmp_path / "uploads"
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=upload_root,
            max_file_bytes=max_file_bytes,
            id_factory=lambda: "upload-1",
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: "catalog-v1",
    )
    app = create_app(
        Settings(environment="test", csv_max_file_bytes=max_file_bytes),
        csv_source_service=service,
    )
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/workspaces/{workspace_id}/sources/csv",
                content=content,
                headers={"content-type": content_type, "x-filename": "data.csv"},
            )
    finally:
        await service.close()

    assert response.status_code == expected_status
    assert list(upload_root.rglob("*.csv")) == []
    assert str(tmp_path) not in response.text


@pytest.mark.anyio
async def test_add_second_csv_and_approve_relationship_over_http(tmp_path: Path) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    audit_store = InMemoryAuditStore()
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
        audit_store=audit_store,
        audit_event_id_factory=lambda: "event-delete-collection",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
    )
    query_service = ReviewedQueryService(
        csv_sources=service,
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
        session_id_factory=lambda: "session-join",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )
    app = create_app(
        Settings(environment="test", csv_max_file_bytes=4096),
        csv_source_service=service,
        reviewed_query_service=query_service,
    )
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            first = await client.post(
                "/api/v1/workspaces/workspace-1/sources/csv",
                content=b"customer_id,net_revenue\n1,100\n2,75\n",
                headers={"content-type": "text/csv", "x-filename": "orders.csv"},
            )
            cross_workspace_addition = await client.post(
                "/api/v1/workspaces/workspace-2/sources/source-1/csv-files",
                content=b"customer_id,segment\n1,Enterprise\n2,SMB\n",
                headers={"content-type": "text/csv", "x-filename": "customers.csv"},
            )
            second = await client.post(
                "/api/v1/workspaces/workspace-1/sources/source-1/csv-files",
                content=b"customer_id,segment\n1,Enterprise\n2,SMB\n",
                headers={"content-type": "text/csv", "x-filename": "customers.csv"},
            )
            proposal_id = second.json()["relationship_proposals"][0]["proposal_id"]
            review = await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-1",
                    "catalog_version": "catalog-v2",
                    "approved_relationship_ids": [proposal_id],
                },
            )
            active_addition = await client.post(
                "/api/v1/workspaces/workspace-1/sources/source-1/csv-files",
                content=b"customer_id,label\n1,A\n",
                headers={"content-type": "text/csv", "x-filename": "labels.csv"},
            )
            started = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "What is net revenue by customer segment?",
                },
                headers={"Idempotency-Key": "start-join-session"},
            )
            before_approval = await client.post(
                "/api/v1/query-sessions/session-join/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "join-before-approval"},
            )
            approval = await client.post(
                "/api/v1/query-sessions/session-join/approvals",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "approve-join-session"},
            )
            execution = await client.post(
                "/api/v1/query-sessions/session-join/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "join-execution"},
            )
            idempotent_replay = await client.post(
                "/api/v1/query-sessions/session-join/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "join-execution"},
            )
            replay = await client.post(
                "/api/v1/query-sessions/session-join/executions",
                json={"workspace_id": "workspace-1"},
                headers={"Idempotency-Key": "join-execution-again"},
            )
            deletion = await client.post(
                "/api/v1/sources/source-1/deletion",
                json={"workspace_id": "workspace-1"},
            )
    finally:
        await service.close()

    assert first.status_code == 201
    assert cross_workspace_addition.status_code == 404
    assert second.status_code == 201
    assert second.json()["source"]["status"] == "reviewing"
    assert second.json()["catalog"]["version"] == "catalog-v2"
    assert [item["relation_name"] for item in second.json()["files"]] == [
        "uploaded_data",
        "customers",
    ]
    assert second.json()["catalog"]["relationship_count"] == 0
    assert second.json()["relationship_proposals"] == [
        {
            "proposal_id": proposal_id,
            "left_relation": "customers",
            "left_field": "customer_id",
            "right_relation": "uploaded_data",
            "right_field": "customer_id",
            "manual": False,
            "evidence": {
                "left_non_null": 2,
                "left_distinct": 2,
                "right_non_null": 2,
                "right_distinct": 2,
                "shared_distinct": 2,
            },
        }
    ]
    assert "Enterprise" not in second.text
    assert review.status_code == 200
    assert review.json()["source"]["status"] == "active"
    assert review.json()["catalog"]["relationship_count"] == 1
    assert review.json()["catalog"]["relationship_ids"] == [proposal_id]
    assert active_addition.status_code == 422
    assert started.status_code == 201
    assert started.json()["session"]["state"] == "awaiting_approval"
    assert started.json()["plan"]["relationship_ids"] == [proposal_id]
    assert "join_policy" in started.json()["validation"]["checks"]
    assert "approved_relationship_path" in started.json()["validation"]["checks"]
    assert before_approval.status_code == 409
    assert approval.status_code == 200
    assert execution.status_code == 200
    assert execution.json()["result"] == {
        "columns": ["segment", "net_revenue"],
        "rows": [["Enterprise", 100.0], ["SMB", 75.0]],
        "is_truncated": False,
    }
    assert execution.json()["approval"]["status"] == "consumed"
    assert idempotent_replay.status_code == 200
    assert idempotent_replay.json() == execution.json()
    assert replay.status_code == 409
    assert deletion.status_code == 200
    assert list((tmp_path / "uploads").rglob("*.csv")) == []
    audit = await audit_store.read(
        workspace_id="workspace-1",
        session_id="source:source-1",
    )
    assert len(audit.events) == 1


@pytest.mark.anyio
async def test_unapproved_join_abstains_over_http(tmp_path: Path) -> None:
    upload_ids = iter(("upload-orders", "upload-customers"))
    catalog_versions = iter(("catalog-v1", "catalog-v2"))
    service = CsvSourceService(
        file_store=LocalCsvFileStore(
            root=tmp_path / "uploads",
            max_file_bytes=4096,
            id_factory=lambda: next(upload_ids),
        ),
        adapter_factory=CsvDuckDBAdapter,
        source_id_factory=lambda: "source-1",
        catalog_version_factory=lambda: next(catalog_versions),
    )
    query_service = ReviewedQueryService(
        csv_sources=service,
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
        session_id_factory=lambda: "session-abstained",
        clock=lambda: datetime(2026, 11, 24, 14, tzinfo=UTC),
        limits=QueryLimits(timeout_seconds=2, max_rows=100),
    )
    app = create_app(
        Settings(environment="test", csv_max_file_bytes=4096),
        csv_source_service=service,
        reviewed_query_service=query_service,
    )
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post(
                "/api/v1/workspaces/workspace-1/sources/csv",
                content=b"customer_id,net_revenue\n1,100\n",
                headers={"content-type": "text/csv", "x-filename": "orders.csv"},
            )
            second = await client.post(
                "/api/v1/workspaces/workspace-1/sources/source-1/csv-files",
                content=b"customer_id,segment\n1,Enterprise\n",
                headers={"content-type": "text/csv", "x-filename": "customers.csv"},
            )
            await client.post(
                "/api/v1/sources/source-1/catalog/review",
                json={
                    "workspace_id": "workspace-1",
                    "catalog_version": second.json()["catalog"]["version"],
                    "approved_relationship_ids": [],
                },
            )
            started = await client.post(
                "/api/v1/query-sessions",
                json={
                    "workspace_id": "workspace-1",
                    "source_id": "source-1",
                    "question": "What is net revenue by customer segment?",
                },
                headers={"Idempotency-Key": "start-abstained-session"},
            )
    finally:
        await service.close()

    assert started.status_code == 201
    assert started.json()["session"]["state"] == "abstained"
    assert started.json()["evidence"] is None
    assert started.json()["plan"] is None
    assert started.json()["candidate"] is None
    assert started.json()["validation"] is None
    assert started.json()["result"] is None
