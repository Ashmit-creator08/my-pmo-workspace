from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.security import AuthenticatedUser, get_current_user
from app.models.documents import (
    ApproveCandidateRequest,
    ExtractionCandidateListResponse,
    ExtractionCandidateOut,
    ExtractionCandidateUpdate,
)
from app.services import extraction_service

router = APIRouter(prefix="/extractions", tags=["extractions"])


class ReviewNotesBody(BaseModel):
    review_notes: str | None = None


@router.get("/candidates", response_model=ExtractionCandidateListResponse)
def list_candidates_endpoint(
    project_id: UUID | None = Query(default=None),
    document_id: UUID | None = Query(default=None),
    status: str | None = Query(default="pending"),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractionCandidateListResponse:
    items = extraction_service.list_candidates(
        user,
        project_id=project_id,
        document_id=document_id,
        status=status,
    )
    return ExtractionCandidateListResponse(items=items, total=len(items))


@router.get("/candidates/{candidate_id}", response_model=ExtractionCandidateOut)
def get_candidate_endpoint(
    candidate_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractionCandidateOut:
    return extraction_service.get_candidate(user, candidate_id)


@router.patch("/candidates/{candidate_id}", response_model=ExtractionCandidateOut)
def update_candidate_endpoint(
    candidate_id: UUID,
    payload: ExtractionCandidateUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractionCandidateOut:
    return extraction_service.update_candidate(user, candidate_id, payload)


@router.post(
    "/candidates/{candidate_id}/approve",
    response_model=ExtractionCandidateOut,
)
def approve_candidate_endpoint(
    candidate_id: UUID,
    payload: ApproveCandidateRequest | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractionCandidateOut:
    return extraction_service.approve_candidate(
        user,
        candidate_id,
        request=payload,
    )


@router.post(
    "/candidates/{candidate_id}/reject",
    response_model=ExtractionCandidateOut,
)
def reject_candidate_endpoint(
    candidate_id: UUID,
    payload: ReviewNotesBody | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractionCandidateOut:
    notes = payload.review_notes if payload else None
    return extraction_service.reject_candidate(
        user,
        candidate_id,
        review_notes=notes,
    )
