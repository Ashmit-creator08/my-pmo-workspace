from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.task_raid import (
    MilestoneCreate,
    MilestoneListResponse,
    MilestoneOut,
    MilestoneUpdate,
)
from app.services import milestone_service

router = APIRouter(prefix="/milestones", tags=["milestones"])


@router.get("", response_model=MilestoneListResponse)
def list_milestones_endpoint(
    project_id: UUID | None = Query(default=None),
    upcoming: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> MilestoneListResponse:
    items = milestone_service.list_milestones(
        user,
        project_id=project_id,
        upcoming_only=upcoming,
    )
    return MilestoneListResponse(items=items, total=len(items))


@router.post("", response_model=MilestoneOut, status_code=201)
def create_milestone_endpoint(
    payload: MilestoneCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> MilestoneOut:
    return milestone_service.create_milestone(user, payload)


@router.get("/{milestone_id}", response_model=MilestoneOut)
def get_milestone_endpoint(
    milestone_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> MilestoneOut:
    return milestone_service.get_milestone(user, milestone_id)


@router.patch("/{milestone_id}", response_model=MilestoneOut)
def update_milestone_endpoint(
    milestone_id: UUID,
    payload: MilestoneUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> MilestoneOut:
    return milestone_service.update_milestone(user, milestone_id, payload)


@router.delete("/{milestone_id}", status_code=204)
def delete_milestone_endpoint(
    milestone_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    milestone_service.delete_milestone(user, milestone_id)
    return Response(status_code=204)
