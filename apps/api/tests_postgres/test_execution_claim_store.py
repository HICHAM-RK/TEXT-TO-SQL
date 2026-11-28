"""Real PostgreSQL contract tests for durable execution claims."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import psycopg
import pytest

from text_to_sql_api.adapters.postgres_audit import (
    AsyncAuditConnection,
    AuditConnectionFactory,
    PostgresAuditStore,
)
from text_to_sql_api.adapters.postgres_execution_claims import (
    AsyncClaimConnection,
    ClaimConnectionFactory,
    PostgresExecutionClaimStore,
)
from text_to_sql_api.adapters.postgres_progress import (
    AsyncProgressConnection,
    PostgresProgressEventStore,
    ProgressConnectionFactory,
)
from text_to_sql_api.application.contracts import (
    ExecutionClaim,
    ExecutionClaimStatus,
    ProgressEventDraft,
    ProgressStage,
    ProgressStatus,
)
from text_to_sql_api.application.errors import IdempotencyConflictError
from text_to_sql_api.domain import (
    AuditActorType,
    AuditEvent,
    AuditEventKind,
    DuplicateAuditEventError,
    OutOfOrderAuditEventError,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_PATH = REPOSITORY_ROOT / "infra/postgres/migrations/001-stage6-application-metadata.sql"


def _dsn() -> str:
    value = os.environ.get("TEXT_TO_SQL_TEST_APP_DSN")
    if value is None:
        raise RuntimeError("TEXT_TO_SQL_TEST_APP_DSN is required for PostgreSQL contract tests")
    return value


def _connection_factory() -> ClaimConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncClaimConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncClaimConnection, connection)

    return factory


def _audit_connection_factory() -> AuditConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncAuditConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncAuditConnection, connection)

    return factory


def _progress_connection_factory() -> ProgressConnectionFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[AsyncProgressConnection]:
        async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
            yield cast(AsyncProgressConnection, connection)

    return factory


async def _reset_database() -> None:
    migration_sql = MIGRATION_PATH.read_text(encoding="utf-8")
    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        await connection.execute("CREATE SCHEMA IF NOT EXISTS app_metadata")
        await connection.execute(migration_sql)
        await connection.execute(
            "TRUNCATE app_metadata.execution_claims, app_metadata.audit_events, "
            "app_metadata.progress_events RESTART IDENTITY"
        )


def _claim(*, key_hash: str, request_fingerprint: str, session_id: str) -> ExecutionClaim:
    now = datetime(2026, 11, 28, 10, tzinfo=UTC)
    return ExecutionClaim(
        workspace_id="workspace-1",
        key_hash=key_hash,
        request_fingerprint=request_fingerprint,
        session_id=session_id,
        status=ExecutionClaimStatus.IN_FLIGHT,
        created_at=now,
        updated_at=now,
    )


def _audit_event(
    *,
    event_id: str,
    workspace_id: str = "workspace-1",
    occurred_at: datetime | None = None,
) -> AuditEvent:
    return AuditEvent(
        event_id=event_id,
        session_id="session-audit",
        workspace_id=workspace_id,
        actor_type=AuditActorType.SYSTEM,
        kind=AuditEventKind.VALIDATION_COMPLETED,
        occurred_at=occurred_at or datetime(2026, 11, 28, 11, tzinfo=UTC),
        source_id="source-1",
        candidate_fingerprint="e" * 64,
        catalog_version="catalog-v1",
        semantic_version="semantic-v1",
        policy_version="policy-v1",
        execution_id=None,
        status="passed",
    )


@pytest.mark.anyio
async def test_claim_is_atomic_across_connections_and_final_outcomes_are_idempotent() -> None:
    await _reset_database()
    first_store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    second_store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="a" * 64,
        request_fingerprint="b" * 64,
        session_id="session-1",
    )

    first, second = await asyncio.gather(
        first_store.claim(proposed),
        second_store.claim(proposed),
    )

    assert sorted((first.acquired, second.acquired)) == [False, True]
    assert first.claim == proposed
    assert second.claim == proposed

    completed_at = proposed.created_at + timedelta(seconds=1)
    completed = await first_store.complete(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-1",
        completed_at=completed_at,
    )
    replayed_completion = await second_store.complete(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        execution_id="execution-1",
        completed_at=completed_at,
    )
    replayed_claim = await second_store.claim(proposed)

    assert completed.status is ExecutionClaimStatus.COMPLETED
    assert completed.execution_id == "execution-1"
    assert replayed_completion == completed
    assert replayed_claim.claim == completed
    assert replayed_claim.acquired is False

    with pytest.raises(IdempotencyConflictError):
        await first_store.reject(
            workspace_id=proposed.workspace_id,
            key_hash=proposed.key_hash,
            request_fingerprint=proposed.request_fingerprint,
            rejection_type="InvalidTransitionError",
            rejection_message="Query Session is not ready for execution",
            rejected_at=completed_at,
        )


@pytest.mark.anyio
async def test_rejected_claim_is_replayable_and_raw_key_material_is_not_stored() -> None:
    await _reset_database()
    store = PostgresExecutionClaimStore(connection_factory=_connection_factory())
    proposed = _claim(
        key_hash="c" * 64,
        request_fingerprint="d" * 64,
        session_id="session-rejected",
    )
    await store.claim(proposed)

    rejected = await store.reject(
        workspace_id=proposed.workspace_id,
        key_hash=proposed.key_hash,
        request_fingerprint=proposed.request_fingerprint,
        rejection_type="InvalidTransitionError",
        rejection_message="Query Session is not ready for execution",
        rejected_at=proposed.created_at + timedelta(seconds=1),
    )
    replayed = await store.claim(proposed)

    assert rejected.status is ExecutionClaimStatus.REJECTED
    assert rejected.rejection_type == "InvalidTransitionError"
    assert replayed.claim == rejected
    assert replayed.acquired is False

    async with await psycopg.AsyncConnection.connect(_dsn()) as connection:
        cursor = await connection.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'app_metadata' AND table_name = 'execution_claims'"
        )
        columns = {row[0] for row in await cursor.fetchall()}
    assert "idempotency_key" not in columns
    assert "key_hash" in columns


@pytest.mark.anyio
async def test_audit_store_is_append_only_ordered_and_workspace_scoped() -> None:
    await _reset_database()
    store = PostgresAuditStore(connection_factory=_audit_connection_factory())
    first = _audit_event(event_id="event-1")
    second = _audit_event(
        event_id="event-2",
        occurred_at=first.occurred_at + timedelta(seconds=1),
    )
    other_workspace = _audit_event(
        event_id="event-other-workspace",
        workspace_id="workspace-2",
    )

    await store.append(first)
    await store.append(second)
    await store.append(other_workspace)

    trail = await store.read(workspace_id="workspace-1", session_id="session-audit")
    isolated = await store.read(workspace_id="workspace-2", session_id="session-audit")

    assert trail.events == (first, second)
    assert isolated.events == (other_workspace,)

    with pytest.raises(DuplicateAuditEventError):
        await store.append(first)
    with pytest.raises(OutOfOrderAuditEventError):
        await store.append(
            _audit_event(
                event_id="event-too-old",
                occurred_at=first.occurred_at - timedelta(seconds=1),
            )
        )


@pytest.mark.anyio
async def test_progress_store_replays_ordered_workspace_scoped_suffixes() -> None:
    await _reset_database()
    store = PostgresProgressEventStore(connection_factory=_progress_connection_factory())
    now = datetime(2026, 11, 28, 12, tzinfo=UTC)
    first = await store.append(
        ProgressEventDraft(
            workspace_id="workspace-1",
            session_id="session-progress",
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.STARTED,
            display_message="Understanding the question",
            occurred_at=now,
        )
    )
    second = await store.append(
        ProgressEventDraft(
            workspace_id="workspace-1",
            session_id="session-progress",
            stage=ProgressStage.RETRIEVE,
            status=ProgressStatus.COMPLETED,
            display_message="Evidence retrieved",
            occurred_at=now + timedelta(seconds=1),
            artifact_reference="evidence:bundle-1",
        )
    )
    await store.append(
        ProgressEventDraft(
            workspace_id="workspace-2",
            session_id="session-progress",
            stage=ProgressStage.UNDERSTAND,
            status=ProgressStatus.COMPLETED,
            display_message="Question understood",
            occurred_at=now,
        )
    )

    all_events = await store.read_after(
        workspace_id="workspace-1",
        session_id="session-progress",
        after_event_id=None,
        limit=100,
    )
    resumed = await store.read_after(
        workspace_id="workspace-1",
        session_id="session-progress",
        after_event_id=first.event_id,
        limit=100,
    )

    assert all_events == (first, second)
    assert resumed == (second,)
    assert first.event_id < second.event_id
    assert "row" not in first.display_message.casefold()

    with pytest.raises(ValueError, match="between"):
        await store.read_after(
            workspace_id="workspace-1",
            session_id="session-progress",
            after_event_id=None,
            limit=101,
        )
