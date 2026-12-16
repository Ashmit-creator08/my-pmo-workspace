from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.models.project import (
    ProjectCreate,
    ProjectListResponse,
    ProjectOut,
    ProjectUpdate,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=ProjectListResponse)
def list_projects_endpoint(
    q: str | None = Query(default=None, description="Search name, client, category"),
    status: str | None = Query(default=None),
    health: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectListResponse:
    items = project_service.list_projects(
        user,
        query=q,
        status=status,
        health=health,
        include_archived=include_archived,
    )
    return ProjectListResponse(items=items, total=len(items))


@router.post("", response_model=ProjectOut, status_code=201)
def create_project_endpoint(
    payload: ProjectCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectOut:
    return project_service.create_project(user, payload)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project_endpoint(
    project_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectOut:
    return project_service.get_project(user, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project_endpoint(
    project_id: UUID,
    payload: ProjectUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectOut:
    return project_service.update_project(user, project_id, payload)


@router.post("/{project_id}/archive", response_model=ProjectOut)
def archive_project_endpoint(
    project_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectOut:
    return project_service.archive_project(user, project_id)


@router.post("/{project_id}/unarchive", response_model=ProjectOut)
def unarchive_project_endpoint(
    project_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProjectOut:
    return project_service.unarchive_project(user, project_id)
