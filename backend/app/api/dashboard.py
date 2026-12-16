from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.models.project import DashboardResponse
from app.services.dashboard_service import get_dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardResponse)
def read_dashboard(
    project_id: UUID | None = Query(default=None),
    include_archived: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> DashboardResponse:
    return get_dashboard(
        user,
        project_id=project_id,
        include_archived=include_archived,
    )
