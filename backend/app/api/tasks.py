from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.task_raid import (
    TaskCreate,
    TaskListResponse,
    TaskOut,
    TaskUpdate,
)
from app.services import task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=TaskListResponse)
def list_tasks_endpoint(
    project_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    overdue: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> TaskListResponse:
    items = task_service.list_tasks(
        user,
        project_id=project_id,
        query=q,
        status=status,
        priority=priority,
        overdue_only=overdue,
    )
    return TaskListResponse(items=items, total=len(items))


@router.post("", response_model=TaskOut, status_code=201)
def create_task_endpoint(
    payload: TaskCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> TaskOut:
    return task_service.create_task(user, payload)


@router.get("/{task_id}", response_model=TaskOut)
def get_task_endpoint(
    task_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> TaskOut:
    return task_service.get_task(user, task_id)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task_endpoint(
    task_id: UUID,
    payload: TaskUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> TaskOut:
    return task_service.update_task(user, task_id, payload)


@router.delete("/{task_id}", status_code=204)
def delete_task_endpoint(
    task_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    task_service.delete_task(user, task_id)
    return Response(status_code=204)
