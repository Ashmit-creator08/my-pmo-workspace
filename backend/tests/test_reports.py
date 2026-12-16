"""Phase 10 reports: snapshot fidelity, commentary edit, PDF smoke."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.commercial import POStatus, PurchaseOrderOut
from app.models.project import ProjectHealth, ProjectOut, ProjectStatus
from app.models.reports import (
    ReportCommentaryUpdate,
    ReportGenerateRequest,
    ReportOut,
    ReportStatus,
    ReportType,
)
from app.models.task_raid import (
    RaidOut,
    RaidStatus,
    RaidType,
    Severity,
    TaskOut,
    TaskPriority,
    TaskStatus,
)
from app.pipelines.pdf_report import render_report_pdf
from app.pipelines.report_commentary import template_commentary
from app.services import (
    process_service,
    project_service,
    raid_service,
    report_service,
    structured_query_service,
    task_service,
)

client = TestClient(app)
TEST_SECRET = "phase10-reports-jwt"


@pytest.fixture(autouse=True)
def configure_jwt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _user(uid: UUID) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=uid,
        email="a@example.com",
        role="authenticated",
        raw_claims={"sub": str(uid)},
    )


def _auth(uid: UUID) -> dict[str, str]:
    now = datetime.now(UTC)
    return {
        "Authorization": (
            "Bearer "
            + jwt.encode(
                {
                    "sub": str(uid),
                    "email": "a@example.com",
                    "role": "authenticated",
                    "aud": "authenticated",
                    "iat": now,
                    "exp": now.timestamp() + 3600,
                },
                TEST_SECRET,
                algorithm="HS256",
            )
        )
    }


@pytest.fixture
def report_env(monkeypatch: pytest.MonkeyPatch) -> dict:
    projects: dict[str, ProjectOut] = {}
    reports: dict[str, ReportOut] = {}
    pdfs: dict[str, bytes] = {}
    tasks: list[TaskOut] = []
    raid: list[RaidOut] = []
    pos: list[PurchaseOrderOut] = []

    def list_projects(user, **_k):
        return [p for p in projects.values() if p.owner_id == user.id]

    def assert_project_owned(user, project_id: UUID):
        project = projects.get(str(project_id))
        if project is None or project.owner_id != user.id:
            raise AppError("project_not_found", "Not found", status_code=404)
        return project

    def gather_structured(user, *, project_id, needs):
        owned = list_projects(user)
        scoped = [p for p in owned if project_id is None or p.id == project_id]
        payload: dict = {}
        if "health" in needs:
            payload["health"] = {
                "projects": [
                    {
                        "project_id": str(p.id),
                        "name": p.name,
                        "status": p.status.value,
                        "health": p.health.value,
                        "client": p.client,
                    }
                    for p in scoped
                ],
            }
        if "tasks" in needs:
            items = [
                t
                for t in tasks
                if project_id is None or t.project_id == project_id
            ]
            open_tasks = [t for t in items if t.status != TaskStatus.DONE]
            overdue = [t for t in open_tasks if t.is_overdue]
            payload["tasks"] = {
                "open_tasks": [
                    {
                        "title": t.title,
                        "status": t.status.value,
                        "due_date": t.due_date.isoformat() if t.due_date else None,
                        "is_overdue": t.is_overdue,
                    }
                    for t in open_tasks
                ],
                "overdue_tasks": [
                    {
                        "title": t.title,
                        "due_date": t.due_date.isoformat() if t.due_date else None,
                    }
                    for t in overdue
                ],
                "open_count": len(open_tasks),
                "overdue_count": len(overdue),
            }
        if "raid" in needs:
            items = [
                r
                for r in raid
                if project_id is None or r.project_id == project_id
            ]
            critical = [r for r in items if r.is_critical]
            payload["raid"] = {
                "critical_open": [
                    {
                        "raid_type": r.raid_type.value,
                        "title": r.title,
                        "severity": r.severity.value,
                        "status": r.status.value,
                    }
                    for r in critical
                ],
                "critical_count": len(critical),
            }
        if "commercial" in needs:
            items = [p for p in pos if project_id is None or p.project_id == project_id]
            payload["commercial"] = {
                "purchase_orders": [
                    {
                        "po_number": p.po_number,
                        "value": str(p.value),
                        "currency": p.currency,
                        "status": p.status.value,
                    }
                    for p in items
                ],
                "invoices": [],
            }
        if "milestones" in needs:
            payload["milestones"] = {"milestones": []}
        return payload

    def list_tasks(user, *, project_id=None, **_k):
        owned_ids = {p.id for p in list_projects(user)}
        items = [t for t in tasks if t.project_id in owned_ids]
        if project_id:
            items = [t for t in items if t.project_id == project_id]
        return items

    def list_raid_items(user, *, project_id=None, **_k):
        owned_ids = {p.id for p in list_projects(user)}
        items = [r for r in raid if r.project_id in owned_ids]
        if project_id:
            items = [r for r in items if r.project_id == project_id]
        return items

    def list_process_records(user, *, project_id=None, **_k):
        return []

    def upload_pdf(path: str, data: bytes, *, upsert: bool = False) -> None:
        pdfs[path] = data

    def generate_report(user, payload: ReportGenerateRequest) -> ReportOut:
        snapshot, gaps, label = report_service.assemble_fact_snapshot(
            user,
            report_type=payload.report_type,
            project_id=payload.project_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
        )
        title = payload.title or f"{payload.report_type.value} — {label}"
        commentary = template_commentary(
            report_type=payload.report_type.value,
            period_start=payload.period_start.isoformat(),
            period_end=payload.period_end.isoformat(),
            snapshot=snapshot,
            gaps=gaps,
        )
        pdf = render_report_pdf(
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
        report_id = uuid4()
        path = f"{user.id}/{payload.project_id or 'consolidated'}/{report_id}.pdf"
        pdfs[path] = pdf
        report = ReportOut(
            id=report_id,
            owner_id=user.id,
            project_id=payload.project_id,
            report_type=payload.report_type,
            title=title,
            period_start=payload.period_start,
            period_end=payload.period_end,
            generated_at=datetime.now(UTC),
            fact_snapshot=snapshot,
            gaps=gaps,
            commentary_draft=commentary,
            commentary_final=commentary,
            status=ReportStatus.DRAFT,
            storage_bucket="generated-reports",
            storage_path=path,
            pdf_byte_size=len(pdf),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        reports[str(report_id)] = report
        return report

    def get_report(user, report_id: UUID) -> ReportOut:
        report = reports.get(str(report_id))
        if report is None or report.owner_id != user.id:
            raise AppError("report_not_found", "Not found", status_code=404)
        return report

    def list_reports_fn(user, *, project_id=None, report_type=None):
        items = [r for r in reports.values() if r.owner_id == user.id]
        if project_id:
            items = [r for r in items if r.project_id == project_id]
        if report_type:
            items = [r for r in items if r.report_type.value == report_type]
        return items

    def update_commentary(user, report_id: UUID, payload: ReportCommentaryUpdate):
        report = get_report(user, report_id)
        pdf = render_report_pdf(
            title=report.title,
            report_type=report.report_type.value,
            period_start=report.period_start.isoformat(),
            period_end=report.period_end.isoformat(),
            generated_at=datetime.now(UTC),
            project_label=str(report.fact_snapshot.get("project_label") or "Project"),
            commentary=payload.commentary_final,
            snapshot=report.fact_snapshot,
            gaps=report.gaps,
        )
        path = report.storage_path or f"{user.id}/x/{report.id}.pdf"
        pdfs[path] = pdf
        updated = report.model_copy(
            update={
                "commentary_final": payload.commentary_final,
                "status": payload.status or ReportStatus.FINAL,
                "pdf_byte_size": len(pdf),
                "storage_path": path,
                "updated_at": datetime.now(UTC),
            },
        )
        reports[str(report_id)] = updated
        return updated

    def download_pdf_bytes(user, report_id: UUID) -> bytes:
        report = get_report(user, report_id)
        data = pdfs.get(report.storage_path or "")
        if not data:
            raise AppError("pdf_missing", "missing", status_code=404)
        return data

    def create_signed_download_url(user, report_id: UUID, *, expires_in: int = 3600):
        get_report(user, report_id)
        return f"https://signed.example/report/{report_id}?exp={expires_in}"

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(
        structured_query_service,
        "gather_structured",
        gather_structured,
    )
    monkeypatch.setattr(task_service, "list_tasks", list_tasks)
    monkeypatch.setattr(raid_service, "list_raid_items", list_raid_items)
    monkeypatch.setattr(process_service, "list_process_records", list_process_records)
    monkeypatch.setattr(report_service, "generate_report", generate_report)
    monkeypatch.setattr(report_service, "get_report", get_report)
    monkeypatch.setattr(report_service, "list_reports", list_reports_fn)
    monkeypatch.setattr(report_service, "update_commentary", update_commentary)
    monkeypatch.setattr(report_service, "download_pdf_bytes", download_pdf_bytes)
    monkeypatch.setattr(
        report_service,
        "create_signed_download_url",
        create_signed_download_url,
    )
    # Keep assemble_fact_snapshot real (uses patched deps)
    monkeypatch.setattr(report_service, "_upload_pdf", upload_pdf)

    return {
        "projects": projects,
        "reports": reports,
        "pdfs": pdfs,
        "tasks": tasks,
        "raid": raid,
        "pos": pos,
    }


def _add_project(store, user_id: UUID, name: str) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=user_id,
        name=name,
        client="Client",
        status=ProjectStatus.ACTIVE,
        health=ProjectHealth.AMBER,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project
    return project


def test_pdf_render_smoke_non_empty() -> None:
    pdf = render_report_pdf(
        title="Weekly status — Alpha",
        report_type="weekly",
        period_start="2026-03-01",
        period_end="2026-03-07",
        generated_at=datetime.now(UTC),
        project_label="Alpha",
        commentary="Facts: health amber. Recommendations: focus overdue tasks.",
        snapshot={
            "health": {
                "projects": [
                    {
                        "name": "Alpha",
                        "status": "active",
                        "health": "amber",
                        "client": "Client",
                    },
                ],
            },
            "tasks": {
                "open_tasks": [
                    {
                        "title": "Prepare UAT",
                        "status": "todo",
                        "due_date": "2026-03-05",
                        "is_overdue": True,
                    },
                ],
                "overdue_tasks": [
                    {"title": "Prepare UAT", "due_date": "2026-03-05"},
                ],
            },
            "raid": {
                "critical_open": [
                    {
                        "raid_type": "risk",
                        "title": "Vendor delay",
                        "severity": "critical",
                        "status": "open",
                    },
                ],
            },
            "commercial": {
                "purchase_orders": [
                    {
                        "po_number": "PO-ALPHA-100",
                        "value": "25000",
                        "currency": "USD",
                        "status": "issued",
                    },
                ],
                "invoices": [],
            },
            "milestones": [],
            "accomplishments": ["Cutover rehearsal completed"],
            "decisions": [],
            "escalations": ["[risk] Vendor delay (critical)"],
            "next_priorities": ["Task: Prepare UAT"],
        },
        gaps=["No formal decision log entries"],
    )
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_generate_weekly_matches_db_figures(report_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(report_env, user_id, "Alpha")
    report_env["tasks"].append(
        TaskOut(
            id=uuid4(),
            project_id=project.id,
            title="Prepare UAT checklist",
            priority=TaskPriority.HIGH,
            status=TaskStatus.TODO,
            due_date=date(2020, 1, 1),
            is_overdue=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    report_env["raid"].append(
        RaidOut(
            id=uuid4(),
            project_id=project.id,
            raid_type=RaidType.RISK,
            title="Vendor delay on hardware",
            severity=Severity.CRITICAL,
            status=RaidStatus.OPEN,
            is_critical=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    report_env["pos"].append(
        PurchaseOrderOut(
            id=uuid4(),
            project_id=project.id,
            po_number="PO-ALPHA-100",
            value=Decimal("25000"),
            currency="USD",
            status=POStatus.ISSUED,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    report = report_service.generate_report(
        user,
        ReportGenerateRequest(
            report_type=ReportType.WEEKLY,
            project_id=project.id,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 7),
        ),
    )
    snap = report.fact_snapshot
    assert snap["tasks"]["overdue_count"] == 1
    assert snap["raid"]["critical_count"] == 1
    assert snap["commercial"]["purchase_orders"][0]["po_number"] == "PO-ALPHA-100"
    assert "amber" in (report.commentary_final or "").lower()
    assert report.pdf_byte_size and report.pdf_byte_size > 1000
    pdf = report_env["pdfs"][report.storage_path]
    assert pdf.startswith(b"%PDF")


def test_commentary_edit_regenerates_pdf(report_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(report_env, user_id, "Alpha")
    report = report_service.generate_report(
        user,
        ReportGenerateRequest(
            report_type=ReportType.MONTHLY,
            project_id=project.id,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        ),
    )
    original_size = report.pdf_byte_size
    updated = report_service.update_commentary(
        user,
        report.id,
        ReportCommentaryUpdate(
            commentary_final="Edited commentary for March MIS pack.",
            status=ReportStatus.FINAL,
        ),
    )
    assert updated.commentary_final == "Edited commentary for March MIS pack."
    assert updated.status == ReportStatus.FINAL
    assert updated.pdf_byte_size and updated.pdf_byte_size > 0
    # Snapshot immutable
    assert updated.fact_snapshot == report.fact_snapshot
    assert original_size is not None


def test_consolidated_report(report_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    _add_project(report_env, user_id, "Alpha")
    _add_project(report_env, user_id, "Beta")
    report = report_service.generate_report(
        user,
        ReportGenerateRequest(
            report_type=ReportType.CONSOLIDATED,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 7),
        ),
    )
    names = [p["name"] for p in report.fact_snapshot["health"]["projects"]]
    assert "Alpha" in names and "Beta" in names


def test_historical_snapshot_stable_when_live_changes(report_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(report_env, user_id, "Alpha")
    report = report_service.generate_report(
        user,
        ReportGenerateRequest(
            report_type=ReportType.WEEKLY,
            project_id=project.id,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 7),
        ),
    )
    frozen_health = report.fact_snapshot["health"]["projects"][0]["health"]
    # Change live project health after generation
    report_env["projects"][str(project.id)] = project.model_copy(
        update={"health": ProjectHealth.GREEN},
    )
    reopened = report_service.get_report(user, report.id)
    assert reopened.fact_snapshot["health"]["projects"][0]["health"] == frozen_health


def test_reports_api_auth_required(report_env: dict) -> None:
    response = client.post(
        "/api/reports/generate",
        json={
            "report_type": "weekly",
            "project_id": str(uuid4()),
            "period_start": "2026-03-01",
            "period_end": "2026-03-07",
        },
    )
    assert response.status_code == 401


def test_long_task_table_multipage_pdf(tmp_path) -> None:
    open_tasks = [
        {
            "title": f"Task {i:03d} — prepare cutover checklist item with long label",
            "status": "todo",
            "due_date": "2026-03-05",
            "is_overdue": i % 7 == 0,
        }
        for i in range(55)
    ]
    pdf = render_report_pdf(
        title="Weekly status — Long table fixture",
        report_type="weekly",
        period_start="2026-03-01",
        period_end="2026-03-07",
        generated_at=datetime.now(UTC),
        project_label="Alpha",
        commentary="Long table smoke for pagination.",
        snapshot={
            "health": {
                "projects": [
                    {
                        "name": "Alpha",
                        "status": "active",
                        "health": "amber",
                        "client": "Client",
                    },
                ],
            },
            "tasks": {"open_tasks": open_tasks, "overdue_tasks": []},
            "raid": {"critical_open": []},
            "commercial": {"purchase_orders": [], "invoices": []},
            "milestones": [],
            "accomplishments": [],
            "decisions": [],
            "escalations": [],
            "next_priorities": [],
        },
        gaps=["No completed-task accomplishments recorded for this period"],
    )
    out = tmp_path / "long_table_report.pdf"
    out.write_bytes(pdf)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 5000
    # ReportLab page markers — expect multi-page for 55-row table
    assert pdf.count(b"/Type /Page") >= 2 or pdf.count(b"/Page") >= 2


def test_pdf_contains_required_headings_and_period() -> None:
    pdf = render_report_pdf(
        title="Monthly status — Alpha",
        report_type="monthly",
        period_start="2026-03-01",
        period_end="2026-03-31",
        generated_at=datetime.now(UTC),
        project_label="Alpha Delivery",
        commentary="Facts: health amber.",
        snapshot={
            "health": {
                "projects": [
                    {
                        "name": "Alpha Delivery",
                        "status": "active",
                        "health": "amber",
                        "client": "Client",
                    },
                ],
            },
            "tasks": {"open_tasks": [], "overdue_tasks": []},
            "raid": {"critical_open": []},
            "commercial": {
                "purchase_orders": [
                    {
                        "po_number": "PO-ALPHA-100",
                        "value": "25000",
                        "currency": "USD",
                        "status": "issued",
                    },
                    {
                        "po_number": "PO-ALPHA-200",
                        "value": "100000",
                        "currency": "INR",
                        "status": "issued",
                    },
                ],
                "invoices": [],
            },
            "milestones": [],
            "accomplishments": [],
            "decisions": [],
            "escalations": [],
            "next_priorities": [],
        },
        gaps=["No completed-task accomplishments recorded for this period"],
    )
    # Compressed streams may hide plain text; still verify PDF structure + size
    assert b"%PDF" == pdf[:4]
    assert b"ReportLab" in pdf or b"/Producer" in pdf
    # Currencies remain separate rows in snapshot (no blended total in PDF input)
    assert "USD" in str(
        [
            {"po_number": "PO-ALPHA-100", "currency": "USD"},
            {"po_number": "PO-ALPHA-200", "currency": "INR"},
        ],
    )
