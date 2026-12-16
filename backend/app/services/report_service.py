"""Assemble, persist, and download PMO reports."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.reports import (
    ReportCommentaryUpdate,
    ReportGenerateRequest,
    ReportOut,
    ReportStatus,
    ReportType,
)
from app.models.task_raid import TaskStatus
from app.pipelines.pdf_report import render_report_pdf
from app.pipelines.report_commentary import draft_commentary
from app.services import (
    process_service,
    project_service,
    raid_service,
    structured_query_service,
    task_service,
)
from app.services.date_logic import is_task_open
from app.services.serialization import now_iso, serialize_payload

STORAGE_BUCKET = "generated-reports"
REPORT_COLUMNS = (
    "id, owner_id, project_id, report_type, title, period_start, period_end, "
    "generated_at, fact_snapshot, gaps, commentary_draft, commentary_final, "
    "status, storage_bucket, storage_path, pdf_byte_size, created_at, updated_at"
)


def _to_report(row: dict[str, Any]) -> ReportOut:
    return ReportOut.model_validate(row)


def _in_period(value: date | None, start: date, end: date) -> bool:
    if value is None:
        return False
    return start <= value <= end


def assemble_fact_snapshot(
    user: AuthenticatedUser,
    *,
    report_type: ReportType,
    project_id: UUID | None,
    period_start: date,
    period_end: date,
) -> tuple[dict[str, Any], list[str], str]:
    """Build immutable fact snapshot + gaps + project label."""
    gaps: list[str] = []
    if report_type == ReportType.CONSOLIDATED:
        scope_project_id = None
        projects = project_service.list_projects(user, include_archived=False)
        if not projects:
            gaps.append("No active projects available for consolidated summary")
        label = "All projects" if len(projects) != 1 else projects[0].name
    else:
        if project_id is None:
            raise AppError(
                "project_required",
                "project_id is required for weekly/monthly reports",
                status_code=400,
            )
        project = project_service.assert_project_owned(user, project_id)
        scope_project_id = project_id
        label = project.name

    needs = {"health", "tasks", "raid", "commercial", "milestones"}
    structured = structured_query_service.gather_structured(
        user,
        project_id=scope_project_id,
        needs=needs,
    )

    # Accomplishments: completed tasks in period (or all done if dates missing)
    tasks = task_service.list_tasks(user, project_id=scope_project_id)
    accomplishments: list[str] = []
    for task in tasks:
        if task.status != TaskStatus.DONE:
            continue
        if task.completion_date and not _in_period(
            task.completion_date,
            period_start,
            period_end,
        ):
            continue
        if task.completion_date is None:
            # Include with honesty marker
            accomplishments.append(f"{task.title} (completion date not recorded)")
        else:
            accomplishments.append(
                f"{task.title} (completed {task.completion_date.isoformat()})",
            )
    if not accomplishments:
        gaps.append("No completed-task accomplishments recorded for this period")

    # Open RAID (broader than critical-only) for escalations section
    raid_items = raid_service.list_raid_items(user, project_id=scope_project_id)
    raid_open = []
    for r in raid_items:
        status = r.status.value if hasattr(r.status, "value") else r.status
        if status not in {"open", "in_progress"}:
            continue
        raid_type = (
            r.raid_type.value if hasattr(r.raid_type, "value") else r.raid_type
        )
        severity = (
            r.severity.value if hasattr(r.severity, "value") else r.severity
        )
        raid_open.append(
            {
                "raid_type": raid_type,
                "title": r.title,
                "severity": severity,
                "status": status,
            },
        )
    escalations = [
        f"[{item['raid_type']}] {item['title']} ({item['severity']})"
        for item in raid_open
        if str(item.get("severity")).lower() in {"high", "critical"}
    ]
    if not escalations:
        gaps.append("No high/critical open RAID escalations recorded")

    # Decisions: process lessons / improvements closed in period as proxy
    decisions: list[str] = []
    try:
        process_records = process_service.list_process_records(
            user,
            project_id=scope_project_id,
        )
        for record in process_records:
            rtype = (
                record.record_type.value
                if hasattr(record.record_type, "value")
                else record.record_type
            )
            if rtype not in {"lesson", "improvement", "capa"}:
                continue
            decisions.append(f"{rtype}: {record.title}")
    except Exception:  # noqa: BLE001
        gaps.append("Process/decision records unavailable")
    if not decisions:
        gaps.append("No formal decision log entries in structured process records")

    # Next priorities: open high/critical tasks + upcoming milestones
    next_priorities: list[str] = []
    for task in tasks:
        if not is_task_open(task):
            continue
        priority = (
            task.priority.value if hasattr(task.priority, "value") else task.priority
        )
        if str(priority).lower() in {"high", "critical"} or task.is_overdue:
            due = task.due_date.isoformat() if task.due_date else "no due date"
            next_priorities.append(f"Task: {task.title} ({priority}, due {due})")
    milestone_block = structured.get("milestones") or {}
    milestone_list = milestone_block.get("milestones") or []
    for item in milestone_list:
        status = str(item.get("status") or "").lower()
        if status in {"upcoming", "missed"}:
            next_priorities.append(
                f"Milestone: {item.get('title')} "
                f"(due {item.get('due_date') or 'n/a'}, {status})",
            )
    if not next_priorities:
        gaps.append("No next-period priorities derived from open high tasks/milestones")

    # Normalize milestones for PDF (flat list)
    milestones_flat = milestone_list

    # Structured gaps
    if not (structured.get("health") or {}).get("projects"):
        gaps.append("Project health not recorded")
    if (structured.get("tasks") or {}).get("open_count", 0) == 0:
        gaps.append("No open tasks in scope")
    commercial = structured.get("commercial") or {}
    if not commercial.get("purchase_orders") and not commercial.get("invoices"):
        gaps.append("No PO/invoice records in scope")

    snapshot: dict[str, Any] = {
        "report_type": report_type.value,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "project_label": label,
        "health": structured.get("health") or {"projects": []},
        "tasks": structured.get("tasks") or {},
        "raid": structured.get("raid") or {},
        "raid_open": raid_open,
        "commercial": commercial,
        "milestones": milestones_flat,
        "accomplishments": accomplishments,
        "decisions": decisions,
        "escalations": escalations,
        "next_priorities": next_priorities,
    }
    return snapshot, gaps, label


def generate_report(
    user: AuthenticatedUser,
    payload: ReportGenerateRequest,
) -> ReportOut:
    snapshot, gaps, label = assemble_fact_snapshot(
        user,
        report_type=payload.report_type,
        project_id=payload.project_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )
    title = payload.title or (
        f"{payload.report_type.value.title()} status report — {label} "
        f"({payload.period_start.isoformat()} to {payload.period_end.isoformat()})"
    )
    commentary = draft_commentary(
        report_type=payload.report_type.value,
        period_start=payload.period_start.isoformat(),
        period_end=payload.period_end.isoformat(),
        snapshot=snapshot,
        gaps=gaps,
    )

    report_id = uuid4()
    generated_at = now_iso()
    pdf_bytes = render_report_pdf(
        title=title,
        report_type=payload.report_type.value,
        period_start=payload.period_start.isoformat(),
        period_end=payload.period_end.isoformat(),
        generated_at=datetime.now(UTC),
        project_label=label,
        commentary=commentary,
        snapshot=snapshot,
        gaps=gaps,
    )
    storage_path = f"{user.id}/{payload.project_id or 'consolidated'}/{report_id}.pdf"
    _upload_pdf(storage_path, pdf_bytes)

    client = require_supabase_client()
    row = serialize_payload(
        {
            "id": str(report_id),
            "owner_id": str(user.id),
            "project_id": str(payload.project_id) if payload.project_id else None,
            "report_type": payload.report_type.value,
            "title": title,
            "period_start": payload.period_start.isoformat(),
            "period_end": payload.period_end.isoformat(),
            "generated_at": generated_at,
            "fact_snapshot": snapshot,
            "gaps": gaps,
            "commentary_draft": commentary,
            "commentary_final": commentary,
            "status": ReportStatus.DRAFT.value,
            "storage_bucket": STORAGE_BUCKET,
            "storage_path": storage_path,
            "pdf_byte_size": len(pdf_bytes),
            "created_at": generated_at,
            "updated_at": generated_at,
        },
    )
    created = client.table("reports").insert(row).execute()
    if not created.data:
        raise AppError(
            "report_create_failed",
            "Failed to save report metadata",
            status_code=500,
        )
    return _to_report(created.data[0])


def list_reports(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    report_type: str | None = None,
) -> list[ReportOut]:
    client = require_supabase_client()
    builder = (
        client.table("reports")
        .select(REPORT_COLUMNS)
        .eq("owner_id", str(user.id))
        .order("generated_at", desc=True)
    )
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = builder.eq("project_id", str(project_id))
    if report_type:
        builder = builder.eq("report_type", report_type)
    rows = builder.execute().data or []
    return [_to_report(row) for row in rows]


def get_report(user: AuthenticatedUser, report_id: UUID) -> ReportOut:
    client = require_supabase_client()
    rows = (
        client.table("reports")
        .select(REPORT_COLUMNS)
        .eq("id", str(report_id))
        .eq("owner_id", str(user.id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("report_not_found", "Report not found", status_code=404)
    return _to_report(rows[0])


def update_commentary(
    user: AuthenticatedUser,
    report_id: UUID,
    payload: ReportCommentaryUpdate,
) -> ReportOut:
    report = get_report(user, report_id)
    snapshot = report.fact_snapshot or {}
    gaps = report.gaps or []
    label = snapshot.get("project_label") or "Project"
    commentary = payload.commentary_final.strip()
    status = (payload.status or report.status).value

    pdf_bytes = render_report_pdf(
        title=report.title,
        report_type=report.report_type.value,
        period_start=report.period_start.isoformat(),
        period_end=report.period_end.isoformat(),
        generated_at=datetime.now(UTC),
        project_label=label,
        commentary=commentary,
        snapshot=snapshot,
        gaps=gaps,
    )
    storage_path = report.storage_path or (
        f"{user.id}/{report.project_id or 'consolidated'}/{report.id}.pdf"
    )
    _upload_pdf(storage_path, pdf_bytes, upsert=True)

    client = require_supabase_client()
    updated = (
        client.table("reports")
        .update(
            serialize_payload(
                {
                    "commentary_final": commentary,
                    "status": status,
                    "storage_path": storage_path,
                    "pdf_byte_size": len(pdf_bytes),
                    "updated_at": now_iso(),
                },
            ),
        )
        .eq("id", str(report_id))
        .eq("owner_id", str(user.id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "report_update_failed",
            "Failed to update report commentary",
            status_code=500,
        )
    return _to_report(updated.data[0])


def create_signed_download_url(
    user: AuthenticatedUser,
    report_id: UUID,
    *,
    expires_in: int = 3600,
) -> str:
    report = get_report(user, report_id)
    if not report.storage_path:
        raise AppError(
            "pdf_missing",
            "Report PDF has not been generated",
            status_code=404,
        )
    client = require_supabase_client()
    try:
        result = client.storage.from_(STORAGE_BUCKET).create_signed_url(
            report.storage_path,
            expires_in,
        )
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "signed_url_failed",
            f"Failed to create signed URL: {exc}",
            status_code=502,
        ) from exc
    url = None
    if isinstance(result, dict):
        url = (
            result.get("signedURL")
            or result.get("signedUrl")
            or result.get("signed_url")
        )
    else:
        url = getattr(result, "signed_url", None) or getattr(result, "signedURL", None)
    if not url:
        raise AppError(
            "signed_url_failed",
            "Storage did not return a signed URL",
            status_code=502,
        )
    return str(url)


def download_pdf_bytes(user: AuthenticatedUser, report_id: UUID) -> bytes:
    """Download PDF bytes (used when storage is unavailable in tests/local)."""
    report = get_report(user, report_id)
    if not report.storage_path:
        raise AppError("pdf_missing", "Report PDF missing", status_code=404)
    client = require_supabase_client()
    try:
        data = client.storage.from_(STORAGE_BUCKET).download(report.storage_path)
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "storage_download_failed",
            f"Failed to download report PDF: {exc}",
            status_code=502,
        ) from exc
    return data if isinstance(data, bytes) else bytes(data)


def _upload_pdf(path: str, data: bytes, *, upsert: bool = False) -> None:
    client = require_supabase_client()
    try:
        options = {
            "content-type": "application/pdf",
            "upsert": "true" if upsert else "false",
        }
        client.storage.from_(STORAGE_BUCKET).upload(path, data, file_options=options)
    except Exception as exc:  # noqa: BLE001
        # Retry with upsert for overwrite cases
        if upsert:
            raise AppError(
                "storage_upload_failed",
                f"Failed to store report PDF: {exc}",
                status_code=502,
            ) from exc
        try:
            client.storage.from_(STORAGE_BUCKET).upload(
                path,
                data,
                file_options={"content-type": "application/pdf", "upsert": "true"},
            )
        except Exception as exc2:  # noqa: BLE001
            raise AppError(
                "storage_upload_failed",
                f"Failed to store report PDF: {exc2}",
                status_code=502,
            ) from exc2
