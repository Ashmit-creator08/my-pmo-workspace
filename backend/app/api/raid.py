from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.task_raid import RaidCreate, RaidListResponse, RaidOut, RaidUpdate
from app.services import raid_service

router = APIRouter(prefix="/raid", tags=["raid"])


@router.get("", response_model=RaidListResponse)
def list_raid_endpoint(
    project_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    raid_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    critical: bool = Query(default=False),
    overdue: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> RaidListResponse:
    items = raid_service.list_raid_items(
        user,
        project_id=project_id,
        query=q,
        raid_type=raid_type,
        status=status,
        severity=severity,
        critical_only=critical,
        overdue_only=overdue,
    )
    return RaidListResponse(items=items, total=len(items))


@router.post("", response_model=RaidOut, status_code=201)
def create_raid_endpoint(
    payload: RaidCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> RaidOut:
    return raid_service.create_raid_item(user, payload)


@router.get("/{raid_id}", response_model=RaidOut)
def get_raid_endpoint(
    raid_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> RaidOut:
    return raid_service.get_raid_item(user, raid_id)


@router.patch("/{raid_id}", response_model=RaidOut)
def update_raid_endpoint(
    raid_id: UUID,
    payload: RaidUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> RaidOut:
    return raid_service.update_raid_item(user, raid_id, payload)


@router.delete("/{raid_id}", status_code=204)
def delete_raid_endpoint(
    raid_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    raid_service.delete_raid_item(user, raid_id)
    return Response(status_code=204)
