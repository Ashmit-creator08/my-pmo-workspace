from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.commercial import InvoiceCreate, InvoiceStatus, PurchaseOrderCreate
from app.models.documents import (
    ApproveCandidateRequest,
    CandidateEntityType,
    CandidateStatus,
    ExtractionCandidateOut,
    ExtractionCandidateUpdate,
)
from app.models.process import (
    ProcessPriority,
    ProcessRecordCreate,
    ProcessRecordType,
    ProcessStatus,
)
from app.models.task_raid import (
    MilestoneCreate,
    MilestoneStatus,
    MilestoneUpdate,
    RaidCreate,
    RaidStatus,
    RaidType,
    RaidUpdate,
    Severity,
    TaskCreate,
    TaskPriority,
    TaskStatus,
    TaskUpdate,
)
from app.services import (
    commercial_service,
    document_service,
    milestone_service,
    process_service,
    project_service,
    raid_service,
    task_service,
)
from app.services.serialization import now_iso, serialize_payload

CANDIDATE_COLUMNS = (
    "id, document_id, project_id, owner_id, entity_type, title, payload, "
    "source_locator, confidence, status, review_notes, approved_entity_id, "
    "approved_entity_table, content_hash, created_at, updated_at, reviewed_at"
)


def _to_candidate(
    row: dict[str, Any],
    *,
    possible_duplicate_id: UUID | None = None,
    possible_duplicate_table: str | None = None,
) -> ExtractionCandidateOut:
    payload = row.get("payload") or {}
    if isinstance(payload, str):
        import json

        payload = json.loads(payload)
    return ExtractionCandidateOut.model_validate(
        {
            **row,
            "payload": payload,
            "possible_duplicate_id": possible_duplicate_id,
            "possible_duplicate_table": possible_duplicate_table,
        },
    )


def list_approved_hashes(
    user: AuthenticatedUser,
    *,
    project_id: UUID,
) -> set[str]:
    client = require_supabase_client()
    rows = (
        client.table("extraction_candidates")
        .select("content_hash")
        .eq("owner_id", str(user.id))
        .eq("project_id", str(project_id))
        .eq("status", CandidateStatus.APPROVED.value)
        .execute()
        .data
        or []
    )
    return {row["content_hash"] for row in rows if row.get("content_hash")}


def _find_title_duplicate(
    user: AuthenticatedUser,
    *,
    project_id: UUID,
    entity_type: CandidateEntityType,
    title: str,
) -> tuple[UUID | None, str | None]:
    needle = title.strip().lower()
    if entity_type in {
        CandidateEntityType.TASK,
        CandidateEntityType.ACTION_ITEM,
        CandidateEntityType.DECISION,
        CandidateEntityType.NOTE,
        CandidateEntityType.PROJECT_UPDATE,
    }:
        for task in task_service.list_tasks(user, project_id=project_id):
            if task.title.strip().lower() == needle and task.status not in {
                TaskStatus.DONE,
                TaskStatus.CANCELLED,
            }:
                return task.id, "tasks"
    if entity_type in {
        CandidateEntityType.RISK,
        CandidateEntityType.ISSUE,
        CandidateEntityType.ASSUMPTION,
        CandidateEntityType.DEPENDENCY,
    }:
        for item in raid_service.list_raid_items(user, project_id=project_id):
            if item.title.strip().lower() == needle and item.status not in {
                RaidStatus.CLOSED,
                RaidStatus.MITIGATED,
            }:
                return item.id, "raid_items"
    if entity_type == CandidateEntityType.MILESTONE:
        for item in milestone_service.list_milestones(user, project_id=project_id):
            if item.title.strip().lower() == needle:
                return item.id, "milestones"
    if entity_type == CandidateEntityType.PROCESS_OBSERVATION:
        for item in process_service.list_process_records(
            user,
            project_id=project_id,
        ):
            if (
                item.title.strip().lower() == needle
                and item.status != ProcessStatus.CLOSED
            ):
                return item.id, "process_records"
    return None, None


def list_candidates(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    document_id: UUID | None = None,
    status: str | None = "pending",
) -> list[ExtractionCandidateOut]:
    client = require_supabase_client()
    builder = (
        client.table("extraction_candidates")
        .select(CANDIDATE_COLUMNS)
        .eq("owner_id", str(user.id))
        .order("created_at", desc=True)
    )
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = builder.eq("project_id", str(project_id))
    if document_id is not None:
        document_service.get_document(user, document_id)
        builder = builder.eq("document_id", str(document_id))
    if status:
        builder = builder.eq("status", status)
    rows = builder.execute().data or []
    items: list[ExtractionCandidateOut] = []
    for row in rows:
        candidate = _to_candidate(row)
        dup_id, dup_table = _find_title_duplicate(
            user,
            project_id=candidate.project_id,
            entity_type=candidate.entity_type,
            title=candidate.title,
        )
        items.append(
            candidate.model_copy(
                update={
                    "possible_duplicate_id": dup_id,
                    "possible_duplicate_table": dup_table,
                },
            ),
        )
    return items


def get_candidate(
    user: AuthenticatedUser,
    candidate_id: UUID,
) -> ExtractionCandidateOut:
    client = require_supabase_client()
    rows = (
        client.table("extraction_candidates")
        .select(CANDIDATE_COLUMNS)
        .eq("id", str(candidate_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError(
            "candidate_not_found",
            "Extraction candidate not found",
            status_code=404,
        )
    candidate = _to_candidate(rows[0])
    if candidate.owner_id != user.id:
        raise AppError(
            "candidate_forbidden",
            "Extraction candidate not found",
            status_code=404,
        )
    project_service.assert_project_owned(user, candidate.project_id)
    dup_id, dup_table = _find_title_duplicate(
        user,
        project_id=candidate.project_id,
        entity_type=candidate.entity_type,
        title=candidate.title,
    )
    return candidate.model_copy(
        update={
            "possible_duplicate_id": dup_id,
            "possible_duplicate_table": dup_table,
        },
    )


def create_candidate(
    user: AuthenticatedUser,
    *,
    document_id: UUID,
    project_id: UUID,
    entity_type: str,
    title: str,
    payload: dict[str, Any],
    source_locator: str | None,
    confidence: str | None,
) -> ExtractionCandidateOut:
    client = require_supabase_client()
    now = now_iso()
    content_hash = payload.get("content_hash")
    row = {
        "document_id": str(document_id),
        "project_id": str(project_id),
        "owner_id": str(user.id),
        "entity_type": entity_type,
        "title": title,
        "payload": payload,
        "source_locator": source_locator,
        "confidence": confidence,
        "content_hash": content_hash,
        "status": CandidateStatus.PENDING.value,
        "created_at": now,
        "updated_at": now,
    }
    created = client.table("extraction_candidates").insert(row).execute()
    if not created.data:
        raise AppError(
            "candidate_create_failed",
            "Failed to create extraction candidate",
            status_code=500,
        )
    return _to_candidate(created.data[0])


def delete_pending_for_document(
    user: AuthenticatedUser,
    document_id: UUID,
) -> None:
    document_service.get_document(user, document_id)
    client = require_supabase_client()
    client.table("extraction_candidates").delete().eq(
        "document_id",
        str(document_id),
    ).eq("status", CandidateStatus.PENDING.value).execute()


def update_candidate(
    user: AuthenticatedUser,
    candidate_id: UUID,
    payload: ExtractionCandidateUpdate,
) -> ExtractionCandidateOut:
    current = get_candidate(user, candidate_id)
    if current.status not in {CandidateStatus.PENDING, CandidateStatus.EDITED}:
        raise AppError(
            "candidate_not_editable",
            "Only pending candidates can be edited",
            status_code=409,
        )
    patch = serialize_payload(payload.model_dump(exclude_unset=True))
    if not patch:
        return current
    patch["status"] = CandidateStatus.EDITED.value
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    updated = (
        client.table("extraction_candidates")
        .update(patch)
        .eq("id", str(candidate_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "candidate_update_failed",
            "Failed to update candidate",
            status_code=500,
        )
    return get_candidate(user, candidate_id)


def reject_candidate(
    user: AuthenticatedUser,
    candidate_id: UUID,
    *,
    review_notes: str | None = None,
) -> ExtractionCandidateOut:
    current = get_candidate(user, candidate_id)
    if current.status in {CandidateStatus.APPROVED, CandidateStatus.REJECTED}:
        raise AppError(
            "candidate_already_reviewed",
            "Candidate already reviewed",
            status_code=409,
        )
    client = require_supabase_client()
    updated = (
        client.table("extraction_candidates")
        .update(
            {
                "status": CandidateStatus.REJECTED.value,
                "review_notes": review_notes,
                "reviewed_at": now_iso(),
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(candidate_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "candidate_reject_failed",
            "Failed to reject candidate",
            status_code=500,
        )
    return get_candidate(user, candidate_id)


def _source_note(document_id: UUID, filename: str, locator: str | None) -> str:
    parts = [f"Source document: {filename} ({document_id})"]
    if locator:
        parts.append(f"Locator: {locator}")
    return " | ".join(parts)


def _append_source(existing: str | None, source: str) -> str:
    if not existing:
        return source
    if source in existing:
        return existing
    return f"{existing}\n{source}"


def _link_existing(
    user: AuthenticatedUser,
    *,
    table: str,
    entity_id: UUID,
    source: str,
    project_id: UUID,
) -> None:
    if table == "tasks":
        task = task_service.get_task(user, entity_id)
        if task.project_id != project_id:
            raise AppError(
                "link_project_mismatch",
                "Linked task belongs to another project",
                status_code=422,
            )
        task_service.update_task(
            user,
            entity_id,
            TaskUpdate(notes=_append_source(task.notes, source)),
        )
        return
    if table == "raid_items":
        item = raid_service.get_raid_item(user, entity_id)
        if item.project_id != project_id:
            raise AppError(
                "link_project_mismatch",
                "Linked RAID item belongs to another project",
                status_code=422,
            )
        raid_service.update_raid_item(
            user,
            entity_id,
            RaidUpdate(comments=_append_source(item.comments, source)),
        )
        return
    if table == "milestones":
        item = milestone_service.get_milestone(user, entity_id)
        if item.project_id != project_id:
            raise AppError(
                "link_project_mismatch",
                "Linked milestone belongs to another project",
                status_code=422,
            )
        milestone_service.update_milestone(
            user,
            entity_id,
            MilestoneUpdate(notes=_append_source(item.notes, source)),
        )
        return
    if table == "process_records":
        item = process_service.get_process_record(user, entity_id)
        if item.project_id != project_id:
            raise AppError(
                "link_project_mismatch",
                "Linked process record belongs to another project",
                status_code=422,
            )
        from app.models.process import ProcessRecordUpdate

        process_service.update_process_record(
            user,
            entity_id,
            ProcessRecordUpdate(
                notes=_append_source(item.notes, source),
                document_reference=(item.document_reference or source)[:500],
            ),
        )
        return
    raise AppError(
        "unsupported_link_table",
        f"Cannot link to table {table}",
        status_code=422,
    )


def approve_candidate(
    user: AuthenticatedUser,
    candidate_id: UUID,
    *,
    request: ApproveCandidateRequest | None = None,
) -> ExtractionCandidateOut:
    req = request or ApproveCandidateRequest()
    current = get_candidate(user, candidate_id)
    if current.status == CandidateStatus.APPROVED:
        raise AppError(
            "candidate_already_approved",
            "Candidate already approved",
            status_code=409,
        )
    if current.status == CandidateStatus.REJECTED:
        raise AppError(
            "candidate_rejected",
            "Rejected candidates cannot be approved",
            status_code=409,
        )

    if req.edits is not None:
        current = update_candidate(user, candidate_id, req.edits)

    document = document_service.get_document(user, current.document_id)
    source = _source_note(
        document.id,
        document.original_filename,
        current.source_locator,
    )
    payload = dict(current.payload or {})
    title = current.title
    entity_type = current.entity_type

    if req.link_existing_id is not None:
        table = req.link_existing_table or current.possible_duplicate_table
        if not table:
            raise AppError(
                "link_table_required",
                "link_existing_table is required when linking",
                status_code=422,
            )
        _link_existing(
            user,
            table=table,
            entity_id=req.link_existing_id,
            source=source,
            project_id=current.project_id,
        )
        approved_entity_id = req.link_existing_id
        approved_table = table
    else:
        dup_id, dup_table = _find_title_duplicate(
            user,
            project_id=current.project_id,
            entity_type=entity_type,
            title=str(payload.get("title") or title),
        )
        if dup_id and not req.force_create:
            raise AppError(
                "possible_duplicate",
                "A similar open record already exists; link it or force create",
                status_code=409,
                details={
                    "existing_id": str(dup_id),
                    "existing_table": dup_table,
                },
            )

        approved_entity_id, approved_table = _create_from_candidate(
            user,
            entity_type=entity_type,
            project_id=current.project_id,
            title=title,
            payload=payload,
            source=source,
            document_id=document.id,
        )

    client = require_supabase_client()
    approved_id = str(approved_entity_id) if approved_entity_id else None
    updated = (
        client.table("extraction_candidates")
        .update(
            {
                "status": CandidateStatus.APPROVED.value,
                "approved_entity_id": approved_id,
                "approved_entity_table": approved_table,
                "reviewed_at": now_iso(),
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(candidate_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "candidate_approve_failed",
            "Failed to mark candidate approved",
            status_code=500,
        )
    return get_candidate(user, candidate_id)


def _create_from_candidate(
    user: AuthenticatedUser,
    *,
    entity_type: CandidateEntityType,
    project_id: UUID,
    title: str,
    payload: dict[str, Any],
    source: str,
    document_id: UUID,
) -> tuple[UUID | None, str | None]:
    if entity_type in {CandidateEntityType.TASK, CandidateEntityType.ACTION_ITEM}:
        task = task_service.create_task(
            user,
            TaskCreate(
                project_id=project_id,
                title=str(payload.get("title") or title),
                description=payload.get("description"),
                owner_name=payload.get("owner_name"),
                priority=TaskPriority(
                    str(payload.get("priority") or TaskPriority.MEDIUM.value),
                ),
                status=TaskStatus(
                    str(payload.get("status") or TaskStatus.TODO.value),
                ),
                due_date=payload.get("due_date"),
                notes=source,
            ),
        )
        return task.id, "tasks"

    if entity_type in {
        CandidateEntityType.RISK,
        CandidateEntityType.ISSUE,
        CandidateEntityType.ASSUMPTION,
        CandidateEntityType.DEPENDENCY,
    }:
        raid_type = {
            CandidateEntityType.RISK: RaidType.RISK,
            CandidateEntityType.ISSUE: RaidType.ISSUE,
            CandidateEntityType.ASSUMPTION: RaidType.ASSUMPTION,
            CandidateEntityType.DEPENDENCY: RaidType.DEPENDENCY,
        }[entity_type]
        if payload.get("raid_type"):
            raid_type = RaidType(str(payload["raid_type"]))
        item = raid_service.create_raid_item(
            user,
            RaidCreate(
                project_id=project_id,
                raid_type=raid_type,
                title=str(payload.get("title") or title),
                description=payload.get("description"),
                severity=Severity(
                    str(payload.get("severity") or Severity.MEDIUM.value),
                ),
                status=RaidStatus(
                    str(payload.get("status") or RaidStatus.OPEN.value),
                ),
                owner_name=payload.get("owner_name"),
                mitigation_plan=payload.get("mitigation")
                or payload.get("mitigation_plan"),
                comments=source,
            ),
        )
        return item.id, "raid_items"

    if entity_type == CandidateEntityType.MILESTONE:
        item = milestone_service.create_milestone(
            user,
            MilestoneCreate(
                project_id=project_id,
                title=str(payload.get("title") or title),
                due_date=payload.get("due_date"),
                status=MilestoneStatus(
                    str(payload.get("status") or MilestoneStatus.UPCOMING.value),
                ),
                notes=source,
            ),
        )
        return item.id, "milestones"

    if entity_type == CandidateEntityType.PROCESS_OBSERVATION:
        record_type = ProcessRecordType(
            str(payload.get("record_type") or ProcessRecordType.GAP.value),
        )
        item = process_service.create_process_record(
            user,
            ProcessRecordCreate(
                project_id=project_id,
                record_type=record_type,
                title=str(payload.get("title") or title),
                description=str(payload.get("notes") or ""),
                priority=ProcessPriority.MEDIUM,
                status=ProcessStatus.OPEN,
                notes=source,
                document_reference=str(document_id),
            ),
        )
        return item.id, "process_records"

    if entity_type == CandidateEntityType.COMMERCIAL:
        po_number = payload.get("po_number")
        value = payload.get("value")
        currency = payload.get("currency") or "USD"
        if po_number and value is not None:
            po = commercial_service.create_purchase_order(
                user,
                PurchaseOrderCreate(
                    project_id=project_id,
                    po_number=str(po_number),
                    description=str(payload.get("notes") or title),
                    value=Decimal(str(value)),
                    currency=str(currency),
                    notes=source,
                    attachment_reference=str(document_id),
                ),
            )
            return po.id, "purchase_orders"
        # Incomplete commercial → tracked as task for follow-up
        task = task_service.create_task(
            user,
            TaskCreate(
                project_id=project_id,
                title=str(payload.get("title") or title),
                description=str(payload.get("notes") or ""),
                notes=f"{source} | Candidate type: commercial (incomplete fields)",
            ),
        )
        return task.id, "tasks"

    if entity_type == CandidateEntityType.INVOICE:
        # Invoices require an associated PO; incomplete → follow-up task only.
        invoice_number = payload.get("invoice_number")
        amount = payload.get("amount")
        po_id = payload.get("po_id")
        currency = payload.get("currency") or "USD"
        if invoice_number and amount is not None and po_id:
            inv = commercial_service.create_invoice(
                user,
                InvoiceCreate(
                    project_id=project_id,
                    po_id=UUID(str(po_id)),
                    invoice_number=str(invoice_number),
                    amount=Decimal(str(amount)),
                    currency=str(currency),
                    status=InvoiceStatus.RAISED,
                    notes=source,
                    attachment_reference=str(document_id),
                ),
            )
            return inv.id, "invoices"
        task = task_service.create_task(
            user,
            TaskCreate(
                project_id=project_id,
                title=str(payload.get("title") or title),
                description=str(payload.get("notes") or ""),
                notes=(
                    f"{source} | Candidate type: invoice "
                    "(needs PO link + amount before structured create)"
                ),
            ),
        )
        return task.id, "tasks"

    # Decisions, project updates, notes → explicit task records
    task = task_service.create_task(
        user,
        TaskCreate(
            project_id=project_id,
            title=str(payload.get("title") or title),
            description=str(
                payload.get("notes") or payload.get("description") or "",
            ),
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.TODO,
            notes=f"{source} | Candidate type: {entity_type.value}",
        ),
    )
    return task.id, "tasks"
