from datetime import date
from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.task_raid import (
    MilestoneCreate,
    MilestoneOut,
    MilestoneStatus,
    MilestoneUpdate,
)
from app.services import project_service
from app.services.serialization import now_iso, serialize_payload

MILESTONE_COLUMNS = (
    "id, project_id, title, due_date, status, notes, created_at, updated_at"
)


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_milestone(row: dict[str, Any]) -> MilestoneOut:
    return MilestoneOut.model_validate(row)


def list_milestones(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    upcoming_only: bool = False,
    limit: int | None = None,
) -> list[MilestoneOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("milestones")
            .select(MILESTONE_COLUMNS)
            .eq("project_id", str(project_id))
            .order("due_date", desc=False)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("milestones")
            .select(MILESTONE_COLUMNS)
            .in_("project_id", project_ids)
            .order("due_date", desc=False)
        )

    rows = builder.execute().data or []
    items = [_to_milestone(row) for row in rows]
    if upcoming_only:
        today = date.today()
        items = [
            item
            for item in items
            if item.status != MilestoneStatus.COMPLETED
            and (item.due_date is None or item.due_date >= today)
        ]
    if limit is not None:
        items = items[:limit]
    return items


def get_milestone(user: AuthenticatedUser, milestone_id: UUID) -> MilestoneOut:
    client = require_supabase_client()
    rows = (
        client.table("milestones")
        .select(MILESTONE_COLUMNS)
        .eq("id", str(milestone_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError(
            "milestone_not_found",
            "Milestone not found",
            status_code=404,
        )
    item = _to_milestone(rows[0])
    project_service.assert_project_owned(user, item.project_id)
    return item


def create_milestone(
    user: AuthenticatedUser,
    payload: MilestoneCreate,
) -> MilestoneOut:
    project_service.assert_project_owned(user, payload.project_id)
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row.update({"created_at": now, "updated_at": now})
    created = client.table("milestones").insert(row).execute()
    if not created.data:
        raise AppError(
            "milestone_create_failed",
            "Failed to create milestone",
            status_code=500,
        )
    return _to_milestone(created.data[0])


def update_milestone(
    user: AuthenticatedUser,
    milestone_id: UUID,
    payload: MilestoneUpdate,
) -> MilestoneOut:
    current = get_milestone(user, milestone_id)
    patch = serialize_payload(payload.model_dump(exclude_unset=True))
    if "project_id" in patch and patch["project_id"] is not None:
        project_service.assert_project_owned(user, UUID(str(patch["project_id"])))
    if not patch:
        return current
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    updated = (
        client.table("milestones")
        .update(patch)
        .eq("id", str(milestone_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "milestone_update_failed",
            "Failed to update milestone",
            status_code=500,
        )
    item = _to_milestone(updated.data[0])
    project_service.assert_project_owned(user, item.project_id)
    return item


def delete_milestone(user: AuthenticatedUser, milestone_id: UUID) -> None:
    get_milestone(user, milestone_id)
    client = require_supabase_client()
    client.table("milestones").delete().eq("id", str(milestone_id)).execute()
