"""Deterministic read models for Copilot / reports (Phases 2–5)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.core.security import AuthenticatedUser
from app.services import (
    commercial_service,
    milestone_service,
    project_service,
    raid_service,
    task_service,
)
from app.services.date_logic import is_raid_critical_open, is_task_open, is_task_overdue


def _project_name_map(user: AuthenticatedUser) -> dict[str, str]:
    return {str(p.id): p.name for p in project_service.list_projects(user, include_archived=True)}


def project_health_snapshot(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> dict[str, Any]:
    if project_id is not None:
        project = project_service.assert_project_owned(user, project_id)
        projects = [project]
    else:
        projects = project_service.list_projects(user, include_archived=False)
    return {
        "source": "structured_db",
        "projects": [
            {
                "project_id": str(p.id),
                "name": p.name,
                "status": p.status.value,
                "health": p.health.value,
                "client": p.client,
            }
            for p in projects
        ],
    }


def open_and_overdue_tasks(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> dict[str, Any]:
    tasks = task_service.list_tasks(user, project_id=project_id)
    names = _project_name_map(user)
    open_tasks = [t for t in tasks if is_task_open(t)]
    overdue = [t for t in tasks if is_task_overdue(t)]
    return {
        "source": "structured_db",
        "open_tasks": [
            {
                "id": str(t.id),
                "project_id": str(t.project_id),
                "project_name": names.get(str(t.project_id)),
                "title": t.title,
                "status": t.status.value if hasattr(t.status, "value") else t.status,
                "priority": t.priority.value if hasattr(t.priority, "value") else t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "owner_name": t.owner_name,
                "is_overdue": bool(t.is_overdue),
            }
            for t in open_tasks[:40]
        ],
        "overdue_tasks": [
            {
                "id": str(t.id),
                "project_id": str(t.project_id),
                "project_name": names.get(str(t.project_id)),
                "title": t.title,
                "due_date": t.due_date.isoformat() if t.due_date else None,
            }
            for t in overdue[:40]
        ],
        "open_count": len(open_tasks),
        "overdue_count": len(overdue),
    }


def critical_raid(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> dict[str, Any]:
    items = raid_service.list_raid_items(user, project_id=project_id)
    names = _project_name_map(user)
    critical = [r for r in items if is_raid_critical_open(r)]
    return {
        "source": "structured_db",
        "critical_open": [
            {
                "id": str(r.id),
                "project_id": str(r.project_id),
                "project_name": names.get(str(r.project_id)),
                "raid_type": r.raid_type.value if hasattr(r.raid_type, "value") else r.raid_type,
                "title": r.title,
                "severity": r.severity.value if hasattr(r.severity, "value") else r.severity,
                "status": r.status.value if hasattr(r.status, "value") else r.status,
                "owner_name": r.owner_name,
            }
            for r in critical[:40]
        ],
        "critical_count": len(critical),
        "total_raid_items": len(items),
    }


def commercial_snapshot(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> dict[str, Any]:
    pos = commercial_service.list_purchase_orders(user, project_id=project_id)
    invoices = commercial_service.list_invoices(user, project_id=project_id)
    summary = commercial_service.get_commercial_summary(user, project_id=project_id)
    names = _project_name_map(user)
    return {
        "source": "structured_db",
        "summary": summary.model_dump(mode="json")
        if hasattr(summary, "model_dump")
        else summary,
        "purchase_orders": [
            {
                "id": str(p.id),
                "project_id": str(p.project_id),
                "project_name": names.get(str(p.project_id)),
                "po_number": p.po_number,
                "value": str(p.value),
                "currency": p.currency,
                "status": p.status.value if hasattr(p.status, "value") else p.status,
            }
            for p in pos[:40]
        ],
        "invoices": [
            {
                "id": str(i.id),
                "project_id": str(i.project_id),
                "project_name": names.get(str(i.project_id)),
                "invoice_number": i.invoice_number,
                "amount": str(i.amount),
                "currency": i.currency,
                "status": i.status.value if hasattr(i.status, "value") else i.status,
                "outstanding_amount": str(i.outstanding_amount),
                "pending_reason_display": i.pending_reason_display,
                "is_pending": i.is_pending,
                "is_overdue": i.is_overdue,
            }
            for i in invoices[:40]
        ],
    }


def milestones_snapshot(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> dict[str, Any]:
    items = milestone_service.list_milestones(user, project_id=project_id)
    names = _project_name_map(user)
    return {
        "source": "structured_db",
        "milestones": [
            {
                "id": str(m.id),
                "project_id": str(m.project_id),
                "project_name": names.get(str(m.project_id)),
                "title": m.title,
                "due_date": m.due_date.isoformat() if getattr(m, "due_date", None) else None,
                "status": m.status.value if hasattr(m.status, "value") else m.status,
            }
            for m in items[:40]
        ],
    }


def gather_structured(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None,
    needs: set[str],
) -> dict[str, Any]:
    """Collect only the structured slices requested by the router."""
    payload: dict[str, Any] = {"project_id": str(project_id) if project_id else None}
    if "health" in needs or "projects" in needs:
        payload["health"] = project_health_snapshot(user, project_id=project_id)
    if "tasks" in needs:
        payload["tasks"] = open_and_overdue_tasks(user, project_id=project_id)
    if "raid" in needs:
        payload["raid"] = critical_raid(user, project_id=project_id)
    if "commercial" in needs:
        payload["commercial"] = commercial_snapshot(user, project_id=project_id)
    if "milestones" in needs:
        payload["milestones"] = milestones_snapshot(user, project_id=project_id)
    return payload
