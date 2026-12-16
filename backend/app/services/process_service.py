from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.process import (
    ProcessPriority,
    ProcessRecordCreate,
    ProcessRecordOut,
    ProcessRecordType,
    ProcessRecordUpdate,
    ProcessStatus,
)
from app.models.task_raid import RaidType
from app.services import project_service, raid_service
from app.services.serialization import now_iso, serialize_payload

PROCESS_COLUMNS = (
    "id, project_id, record_type, title, description, owner_name, priority, "
    "target_date, status, notes, document_reference, linked_raid_id, "
    "created_at, updated_at"
)

HIGH_IMPACT = {ProcessPriority.HIGH, ProcessPriority.CRITICAL}
OPEN_STATUSES = {ProcessStatus.OPEN, ProcessStatus.IN_PROGRESS}
LINKABLE_TYPES = {ProcessRecordType.GAP, ProcessRecordType.RCA}


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_record(row: dict[str, Any]) -> ProcessRecordOut:
    return ProcessRecordOut.model_validate(row)


def _validate_linked_issue(
    user: AuthenticatedUser,
    *,
    project_id: UUID,
    record_type: ProcessRecordType,
    linked_raid_id: UUID | None,
) -> None:
    if linked_raid_id is None:
        return
    if record_type not in LINKABLE_TYPES:
        raise AppError(
            "invalid_linked_issue",
            "Only process gaps and RCA records can link to an issue",
            status_code=422,
        )
    issue = raid_service.get_raid_item(user, linked_raid_id)
    if issue.project_id != project_id:
        raise AppError(
            "linked_issue_project_mismatch",
            "Linked issue must belong to the same project",
            status_code=422,
        )
    if issue.raid_type != RaidType.ISSUE:
        raise AppError(
            "linked_issue_type_invalid",
            "Linked RAID item must be an issue",
            status_code=422,
        )


def list_process_records(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    query: str | None = None,
    record_type: str | None = None,
    status: str | None = None,
    priority: str | None = None,
) -> list[ProcessRecordOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("process_records")
            .select(PROCESS_COLUMNS)
            .eq("project_id", str(project_id))
            .order("updated_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("process_records")
            .select(PROCESS_COLUMNS)
            .in_("project_id", project_ids)
            .order("updated_at", desc=True)
        )

    if record_type:
        builder = builder.eq("record_type", record_type)
    if status:
        builder = builder.eq("status", status)
    if priority:
        builder = builder.eq("priority", priority)

    rows = builder.execute().data or []
    items = [_to_record(row) for row in rows]
    if query:
        needle = query.strip().lower()
        items = [
            item
            for item in items
            if needle in item.title.lower()
            or needle in (item.description or "").lower()
            or needle in (item.owner_name or "").lower()
        ]
    return items


def get_process_record(
    user: AuthenticatedUser,
    record_id: UUID,
) -> ProcessRecordOut:
    client = require_supabase_client()
    rows = (
        client.table("process_records")
        .select(PROCESS_COLUMNS)
        .eq("id", str(record_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError(
            "process_not_found",
            "Process record not found",
            status_code=404,
        )
    record = _to_record(rows[0])
    project_service.assert_project_owned(user, record.project_id)
    return record


def create_process_record(
    user: AuthenticatedUser,
    payload: ProcessRecordCreate,
) -> ProcessRecordOut:
    project_service.assert_project_owned(user, payload.project_id)
    _validate_linked_issue(
        user,
        project_id=payload.project_id,
        record_type=payload.record_type,
        linked_raid_id=payload.linked_raid_id,
    )
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row.update({"created_at": now, "updated_at": now})
    created = client.table("process_records").insert(row).execute()
    if not created.data:
        raise AppError(
            "process_create_failed",
            "Failed to create process record",
            status_code=500,
        )
    return _to_record(created.data[0])


def update_process_record(
    user: AuthenticatedUser,
    record_id: UUID,
    payload: ProcessRecordUpdate,
) -> ProcessRecordOut:
    current = get_process_record(user, record_id)
    patch_data = payload.model_dump(exclude_unset=True)
    next_project_id = patch_data.get("project_id", current.project_id)
    next_type = patch_data.get("record_type", current.record_type)
    if "linked_raid_id" in patch_data:
        next_linked = patch_data.get("linked_raid_id")
    else:
        next_linked = current.linked_raid_id

    if isinstance(next_project_id, str):
        next_project_id = UUID(next_project_id)
    if isinstance(next_linked, str):
        next_linked = UUID(next_linked)
    if isinstance(next_type, str):
        next_type = ProcessRecordType(next_type)

    project_service.assert_project_owned(user, next_project_id)
    _validate_linked_issue(
        user,
        project_id=next_project_id,
        record_type=next_type,
        linked_raid_id=next_linked,
    )

    patch = serialize_payload(patch_data)
    if not patch:
        return current
    # Allow clearing optional linked_raid_id explicitly
    if "linked_raid_id" in patch_data and patch_data["linked_raid_id"] is None:
        patch["linked_raid_id"] = None
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    updated = (
        client.table("process_records")
        .update(patch)
        .eq("id", str(record_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "process_update_failed",
            "Failed to update process record",
            status_code=500,
        )
    record = _to_record(updated.data[0])
    project_service.assert_project_owned(user, record.project_id)
    return record


def delete_process_record(user: AuthenticatedUser, record_id: UUID) -> None:
    get_process_record(user, record_id)
    client = require_supabase_client()
    client.table("process_records").delete().eq("id", str(record_id)).execute()


def count_open_high_impact(
    records: list[ProcessRecordOut],
) -> int:
    return sum(
        1
        for record in records
        if record.status in OPEN_STATUSES and record.priority in HIGH_IMPACT
    )
