from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.task_raid import RaidCreate, RaidOut, RaidUpdate
from app.services import project_service
from app.services.date_logic import is_raid_critical_open, is_raid_overdue
from app.services.serialization import now_iso, serialize_payload

RAID_COLUMNS = (
    "id, project_id, raid_type, title, description, severity, probability, "
    "owner_name, identified_date, target_resolution_date, mitigation_plan, "
    "status, comments, created_at, updated_at"
)


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_raid(row: dict[str, Any]) -> RaidOut:
    item = RaidOut.model_validate(
        {**row, "is_critical": False, "is_overdue": False},
    )
    return item.model_copy(
        update={
            "is_critical": is_raid_critical_open(item),
            "is_overdue": is_raid_overdue(item),
        },
    )


def list_raid_items(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    query: str | None = None,
    raid_type: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    critical_only: bool = False,
    overdue_only: bool = False,
) -> list[RaidOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("raid_items")
            .select(RAID_COLUMNS)
            .eq("project_id", str(project_id))
            .order("updated_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("raid_items")
            .select(RAID_COLUMNS)
            .in_("project_id", project_ids)
            .order("updated_at", desc=True)
        )

    if raid_type:
        builder = builder.eq("raid_type", raid_type)
    if status:
        builder = builder.eq("status", status)
    if severity:
        builder = builder.eq("severity", severity)

    rows = builder.execute().data or []
    items = [_to_raid(row) for row in rows]

    if query:
        needle = query.strip().lower()
        items = [
            item
            for item in items
            if needle in item.title.lower()
            or needle in (item.description or "").lower()
            or needle in (item.owner_name or "").lower()
        ]
    if critical_only:
        items = [item for item in items if item.is_critical]
    if overdue_only:
        items = [item for item in items if item.is_overdue]
    return items


def get_raid_item(user: AuthenticatedUser, raid_id: UUID) -> RaidOut:
    client = require_supabase_client()
    rows = (
        client.table("raid_items")
        .select(RAID_COLUMNS)
        .eq("id", str(raid_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("raid_not_found", "RAID item not found", status_code=404)
    item = _to_raid(rows[0])
    project_service.assert_project_owned(user, item.project_id)
    return item


def create_raid_item(user: AuthenticatedUser, payload: RaidCreate) -> RaidOut:
    project_service.assert_project_owned(user, payload.project_id)
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row.update({"created_at": now, "updated_at": now})
    created = client.table("raid_items").insert(row).execute()
    if not created.data:
        raise AppError(
            "raid_create_failed",
            "Failed to create RAID item",
            status_code=500,
        )
    return _to_raid(created.data[0])


def update_raid_item(
    user: AuthenticatedUser,
    raid_id: UUID,
    payload: RaidUpdate,
) -> RaidOut:
    current = get_raid_item(user, raid_id)
    patch = serialize_payload(payload.model_dump(exclude_unset=True))
    if "project_id" in patch and patch["project_id"] is not None:
        project_service.assert_project_owned(user, UUID(str(patch["project_id"])))
    if not patch:
        return current
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    updated = (
        client.table("raid_items")
        .update(patch)
        .eq("id", str(raid_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "raid_update_failed",
            "Failed to update RAID item",
            status_code=500,
        )
    item = _to_raid(updated.data[0])
    project_service.assert_project_owned(user, item.project_id)
    return item


def delete_raid_item(user: AuthenticatedUser, raid_id: UUID) -> None:
    get_raid_item(user, raid_id)
    client = require_supabase_client()
    client.table("raid_items").delete().eq("id", str(raid_id)).execute()
