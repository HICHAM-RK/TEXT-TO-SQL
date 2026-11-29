"""Feedback submission and pending review queue routes."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from text_to_sql_api.application.errors import FeedbackIdempotencyConflictError
from text_to_sql_api.application.feedback import FeedbackService, FeedbackSubmission
from text_to_sql_api.domain import DomainError, FeedbackRating, ReviewCandidate

router = APIRouter(tags=["feedback"])


class SubmitFeedbackRequest(BaseModel):
    workspace_id: str
    rating: FeedbackRating
    corrected_meaning: str | None = Field(default=None, max_length=4_000)
    corrected_sql: str | None = Field(default=None, max_length=20_000)


class FeedbackResponse(BaseModel):
    feedback_id: str
    session_id: str
    rating: str
    corrected_meaning: str | None
    corrected_sql: str | None


class ReviewCandidateResponse(BaseModel):
    review_id: str
    feedback_id: str
    session_id: str
    corrected_meaning: str | None
    corrected_sql: str | None
    status: str


class FeedbackSubmissionResponse(BaseModel):
    feedback: FeedbackResponse
    review_candidate: ReviewCandidateResponse | None


@router.post(
    "/query-sessions/{session_id}/feedback",
    response_model=FeedbackSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_feedback(
    session_id: str,
    command: SubmitFeedbackRequest,
    request: Request,
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1, max_length=200),
    ],
) -> FeedbackSubmissionResponse:
    """Record one judgment and queue proposed corrections for human review."""

    service = cast(FeedbackService, request.app.state.feedback_service)
    try:
        submission = await service.submit(
            workspace_id=command.workspace_id,
            session_id=session_id,
            rating=command.rating,
            corrected_meaning=command.corrected_meaning,
            corrected_sql=command.corrected_sql,
            idempotency_key=idempotency_key,
        )
    except LookupError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query Session was not found in this workspace",
        ) from None
    except (DomainError, FeedbackIdempotencyConflictError) as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from None
    return _submission_response(submission)


@router.get(
    "/workspaces/{workspace_id}/review-candidates",
    response_model=list[ReviewCandidateResponse],
)
async def list_pending_review_candidates(
    workspace_id: str,
    request: Request,
) -> list[ReviewCandidateResponse]:
    """List pending corrections without making them retrieval-eligible."""

    service = cast(FeedbackService, request.app.state.feedback_service)
    candidates = await service.list_pending(workspace_id=workspace_id)
    return [_review_candidate_response(candidate) for candidate in candidates]


def _submission_response(submission: FeedbackSubmission) -> FeedbackSubmissionResponse:
    feedback = submission.feedback
    return FeedbackSubmissionResponse(
        feedback=FeedbackResponse(
            feedback_id=feedback.feedback_id,
            session_id=feedback.session_id,
            rating=feedback.rating.value,
            corrected_meaning=feedback.corrected_meaning,
            corrected_sql=feedback.corrected_sql,
        ),
        review_candidate=(
            _review_candidate_response(submission.review_candidate)
            if submission.review_candidate is not None
            else None
        ),
    )


def _review_candidate_response(candidate: ReviewCandidate) -> ReviewCandidateResponse:
    return ReviewCandidateResponse(
        review_id=candidate.review_id,
        feedback_id=candidate.feedback_id,
        session_id=candidate.session_id,
        corrected_meaning=candidate.corrected_meaning,
        corrected_sql=candidate.corrected_sql,
        status=candidate.status.value,
    )


__all__ = ["router"]
