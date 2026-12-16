from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.project import ProjectCreate, ProjectOut, ProjectUpdate

PROJECT_COLUMNS = (
    "id, owner_id, name, client, description, objectives, scope, "
    "project_manager, start_date, end_date, status, health, category, "
    "stakeholders, notes, archived_at, created_at, updated_at"
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _serialize_payload(data: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key, value in data.items():
        if value is None:
            payload[key] = None
        elif hasattr(value, "value"):
            payload[key] = value.value
        elif hasattr(value, "isoformat"):
            payload[key] = value.isoformat()
        else:
            payload[key] = value
    return payload


def _to_project(row: dict[str, Any]) -> ProjectOut:
    return ProjectOut.model_validate(row)


def list_projects(
    user: AuthenticatedUser,
    *,
    query: str | None = None,
    status: str | None = None,
    health: str | None = None,
    include_archived: bool = False,
) -> list[ProjectOut]:
    client = require_supabase_client()
    builder = (
        client.table("projects")
        .select(PROJECT_COLUMNS)
        .eq("owner_id", str(user.id))
        .order("updated_at", desc=True)
    )
    if not include_archived:
        builder = builder.is_("archived_at", "null")
    if status:
        builder = builder.eq("status", status)
    if health:
        builder = builder.eq("health", health)

    rows = builder.execute().data or []
    projects = [_to_project(row) for row in rows]

    if query:
        needle = query.strip().lower()
        projects = [
            project
            for project in projects
            if needle in project.name.lower()
            or needle in (project.client or "").lower()
            or needle in (project.category or "").lower()
            or needle in (project.project_manager or "").lower()
        ]
    return projects


def get_project(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
    client = require_supabase_client()
    rows = (
        client.table("projects")
        .select(PROJECT_COLUMNS)
        .eq("id", str(project_id))
        .eq("owner_id", str(user.id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError(
            "project_not_found",
            "Project not found",
            status_code=404,
        )
    return _to_project(rows[0])


def create_project(user: AuthenticatedUser, payload: ProjectCreate) -> ProjectOut:
    client = require_supabase_client()
    now = _now_iso()
    row = _serialize_payload(payload.model_dump())
    row.update(
        {
            "owner_id": str(user.id),
            "created_at": now,
            "updated_at": now,
            "archived_at": None,
        },
    )
    created = client.table("projects").insert(row).execute()
    if not created.data:
        raise AppError(
            "project_create_failed",
            "Failed to create project",
            status_code=500,
        )
    return _to_project(created.data[0])


def update_project(
    user: AuthenticatedUser,
    project_id: UUID,
    payload: ProjectUpdate,
) -> ProjectOut:
    get_project(user, project_id)
    client = require_supabase_client()
    patch = _serialize_payload(
        payload.model_dump(exclude_unset=True),
    )
    if not patch:
        return get_project(user, project_id)
    patch["updated_at"] = _now_iso()
    updated = (
        client.table("projects")
        .update(patch)
        .eq("id", str(project_id))
        .eq("owner_id", str(user.id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "project_update_failed",
            "Failed to update project",
            status_code=500,
        )
    return _to_project(updated.data[0])


def archive_project(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
    get_project(user, project_id)
    client = require_supabase_client()
    now = _now_iso()
    updated = (
        client.table("projects")
        .update({"archived_at": now, "updated_at": now})
        .eq("id", str(project_id))
        .eq("owner_id", str(user.id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "project_archive_failed",
            "Failed to archive project",
            status_code=500,
        )
    return _to_project(updated.data[0])


def unarchive_project(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
    get_project(user, project_id)
    client = require_supabase_client()
    updated = (
        client.table("projects")
        .update({"archived_at": None, "updated_at": _now_iso()})
        .eq("id", str(project_id))
        .eq("owner_id", str(user.id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "project_unarchive_failed",
            "Failed to restore project",
            status_code=500,
        )
    return _to_project(updated.data[0])


def assert_project_owned(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
    return get_project(user, project_id)
