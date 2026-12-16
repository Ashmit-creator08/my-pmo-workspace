from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.task_raid import TaskCreate, TaskOut, TaskUpdate
from app.services import project_service
from app.services.date_logic import is_task_overdue
from app.services.serialization import now_iso, serialize_payload

TASK_COLUMNS = (
    "id, project_id, title, description, owner_name, priority, status, "
    "start_date, due_date, completion_date, notes, created_at, updated_at"
)


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_task(row: dict[str, Any]) -> TaskOut:
    task = TaskOut.model_validate({**row, "is_overdue": False})
    return task.model_copy(update={"is_overdue": is_task_overdue(task)})


def list_tasks(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    query: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    overdue_only: bool = False,
) -> list[TaskOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("tasks")
            .select(TASK_COLUMNS)
            .eq("project_id", str(project_id))
            .order("due_date", desc=False)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("tasks")
            .select(TASK_COLUMNS)
            .in_("project_id", project_ids)
            .order("due_date", desc=False)
        )

    if status:
        builder = builder.eq("status", status)
    if priority:
        builder = builder.eq("priority", priority)

    rows = builder.execute().data or []
    tasks = [_to_task(row) for row in rows]

    if query:
        needle = query.strip().lower()
        tasks = [
            task
            for task in tasks
            if needle in task.title.lower()
            or needle in (task.description or "").lower()
            or needle in (task.owner_name or "").lower()
        ]
    if overdue_only:
        tasks = [task for task in tasks if task.is_overdue]
    return tasks


def get_task(user: AuthenticatedUser, task_id: UUID) -> TaskOut:
    client = require_supabase_client()
    rows = (
        client.table("tasks")
        .select(TASK_COLUMNS)
        .eq("id", str(task_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("task_not_found", "Task not found", status_code=404)
    task = _to_task(rows[0])
    project_service.assert_project_owned(user, task.project_id)
    return task


def create_task(user: AuthenticatedUser, payload: TaskCreate) -> TaskOut:
    project_service.assert_project_owned(user, payload.project_id)
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row.update({"created_at": now, "updated_at": now})
    created = client.table("tasks").insert(row).execute()
    if not created.data:
        raise AppError(
            "task_create_failed",
            "Failed to create task",
            status_code=500,
        )
    return _to_task(created.data[0])


def update_task(
    user: AuthenticatedUser,
    task_id: UUID,
    payload: TaskUpdate,
) -> TaskOut:
    current = get_task(user, task_id)
    patch = serialize_payload(payload.model_dump(exclude_unset=True))
    if "project_id" in patch and patch["project_id"] is not None:
        project_service.assert_project_owned(user, UUID(str(patch["project_id"])))
    if not patch:
        return current
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    updated = (
        client.table("tasks")
        .update(patch)
        .eq("id", str(task_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "task_update_failed",
            "Failed to update task",
            status_code=500,
        )
    task = _to_task(updated.data[0])
    project_service.assert_project_owned(user, task.project_id)
    return task


def delete_task(user: AuthenticatedUser, task_id: UUID) -> None:
    get_task(user, task_id)
    client = require_supabase_client()
    client.table("tasks").delete().eq("id", str(task_id)).execute()
