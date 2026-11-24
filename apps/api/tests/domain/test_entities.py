"""Behavior tests for remaining domain entities and value objects."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from inspect import signature

import pytest

from text_to_sql_api.domain import (
    DataSource,
    DataSourceKind,
    Feedback,
    FeedbackRating,
    Intent,
    InvalidTransitionError,
    QueryResultSummary,
    ReviewCandidate,
    ReviewStatus,
    SemanticDefinitionSet,
    SemanticDefinitionStatus,
    SourceStatus,
    Workspace,
)


def test_data_source_requires_review_before_activation() -> None:
    source = DataSource.create(
        source_id="source-1",
        workspace_id="workspace-1",
        kind=DataSourceKind.CSV,
        dialect="duckdb",
    )

    with pytest.raises(InvalidTransitionError):
        source.transition_to(SourceStatus.ACTIVE)

    source = source.transition_to(SourceStatus.REVIEWING)
    source = source.activate(catalog_version="catalog-v1")
    assert source.active_catalog_version == "catalog-v1"
    source = source.transition_to(SourceStatus.DISABLED)
    source = source.transition_to(SourceStatus.DELETED)
    assert source.status is SourceStatus.DELETED


def test_reviewing_csv_source_can_be_deleted_before_activation() -> None:
    source = DataSource.create(
        source_id="source-1",
        workspace_id="workspace-1",
        kind=DataSourceKind.CSV,
        dialect="duckdb",
    ).transition_to(SourceStatus.REVIEWING)

    deleted = source.transition_to(SourceStatus.DELETED)

    assert deleted.status is SourceStatus.DELETED


def test_only_an_approved_semantic_definition_set_is_retrievable() -> None:
    definitions = SemanticDefinitionSet.create(
        definition_set_id="semantic-1",
        workspace_id="workspace-1",
        version="semantic-v1",
    )
    assert definitions.status is SemanticDefinitionStatus.DRAFT
    assert definitions.is_retrievable is False

    approved = definitions.approve(approved_at=datetime(2026, 11, 24, tzinfo=UTC))
    assert approved.status is SemanticDefinitionStatus.APPROVED
    assert approved.is_retrievable is True


def test_domain_values_are_immutable_and_result_summary_has_no_rows() -> None:
    workspace = Workspace(workspace_id="workspace-1", name="Local workspace")
    intent = Intent(
        entities=("sale",),
        metrics=("net_revenue",),
        dimensions=("region",),
        filters=(),
        time_scope=None,
        expected_grain="region",
        output_shape="table",
        unresolved_terms=(),
    )

    with pytest.raises(FrozenInstanceError):
        workspace.__setattr__("name", "Changed")
    with pytest.raises(FrozenInstanceError):
        intent.__setattr__("metrics", ())
    assert "rows" not in signature(QueryResultSummary).parameters


def test_feedback_correction_enters_review_without_becoming_approved() -> None:
    feedback = Feedback(
        feedback_id="feedback-1",
        session_id="session-1",
        rating=FeedbackRating.NEEDS_CORRECTION,
        corrected_meaning="Use net revenue after refunds",
        corrected_sql="SELECT SUM(net_revenue) FROM sales",
    )

    candidate = ReviewCandidate.from_feedback(review_id="review-1", feedback=feedback)

    assert candidate.status is ReviewStatus.PENDING
    assert candidate.is_retrievable is False
