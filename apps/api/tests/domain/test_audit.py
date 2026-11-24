"""Behavior tests for append-only, privacy-shaped audit history."""

from datetime import UTC, datetime, timedelta
from inspect import signature

import pytest

from text_to_sql_api.domain import (
    AuditEvent,
    AuditEventKind,
    AuditTrail,
    DuplicateAuditEventError,
    OutOfOrderAuditEventError,
)


def test_appending_an_audit_event_returns_new_history_without_mutating_the_old_one() -> None:
    original = AuditTrail.empty(session_id="session-1")
    event = AuditEvent(
        event_id="event-1",
        session_id="session-1",
        kind=AuditEventKind.VALIDATION_COMPLETED,
        occurred_at=datetime(2026, 11, 24, tzinfo=UTC),
        source_id="source-1",
        candidate_fingerprint="fingerprint-1",
        execution_id=None,
        status="passed",
    )

    updated = original.append(event)

    assert original.events == ()
    assert updated.events == (event,)
    with pytest.raises(DuplicateAuditEventError, match="event-1"):
        updated.append(event)


def test_audit_event_interface_has_no_arbitrary_row_or_secret_payload() -> None:
    parameters = signature(AuditEvent).parameters

    assert "rows" not in parameters
    assert "secret" not in parameters
    assert "payload" not in parameters


def test_audit_events_must_be_appended_in_time_order() -> None:
    first_time = datetime(2026, 11, 24, 12, tzinfo=UTC)
    trail = AuditTrail.empty(session_id="session-1").append(
        AuditEvent(
            event_id="event-1",
            session_id="session-1",
            kind=AuditEventKind.EXECUTION_ATTEMPTED,
            occurred_at=first_time,
            source_id="source-1",
            candidate_fingerprint="fingerprint-1",
            execution_id="execution-1",
            status="attempted",
        )
    )

    with pytest.raises(OutOfOrderAuditEventError, match="time order"):
        trail.append(
            AuditEvent(
                event_id="event-2",
                session_id="session-1",
                kind=AuditEventKind.EXECUTION_FAILED,
                occurred_at=first_time - timedelta(seconds=1),
                source_id="source-1",
                candidate_fingerprint="fingerprint-1",
                execution_id="execution-1",
                status="failed",
            )
        )
