from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from app.models.commercial import (
    CommercialSummary,
    CurrencyTotals,
    InvoiceOut,
    InvoiceStatus,
)
from app.models.process import (
    ProcessPriority,
    ProcessRecordOut,
    ProcessRecordType,
    ProcessStatus,
)
from app.models.project import ProjectHealth, ProjectOut, ProjectStatus
from app.models.task_raid import (
    MilestoneOut,
    MilestoneStatus,
    RaidOut,
    RaidStatus,
    RaidType,
    Severity,
    TaskOut,
    TaskPriority,
    TaskStatus,
)
from app.services.dashboard_service import (
    build_dashboard,
    compute_commercial_metrics,
    compute_process_metrics,
    compute_project_metrics,
    compute_raid_metrics,
    compute_task_metrics,
)


def _project(
    *,
    status: ProjectStatus = ProjectStatus.ACTIVE,
    health: ProjectHealth = ProjectHealth.GREEN,
    archived: bool = False,
) -> ProjectOut:
    owner_id = uuid4()
    return ProjectOut(
        id=uuid4(),
        owner_id=owner_id,
        name="Demo",
        client="Acme",
        status=status,
        health=health,
        archived_at=datetime.now(UTC) if archived else None,
        updated_at=datetime.now(UTC),
    )


def test_compute_project_metrics_counts_status_and_health() -> None:
    projects = [
        _project(status=ProjectStatus.ACTIVE, health=ProjectHealth.GREEN),
        _project(status=ProjectStatus.ACTIVE, health=ProjectHealth.AMBER),
        _project(status=ProjectStatus.PLANNING, health=ProjectHealth.NOT_ASSESSED),
        _project(
            status=ProjectStatus.COMPLETED,
            health=ProjectHealth.RED,
            archived=True,
        ),
    ]

    metrics = compute_project_metrics(projects)

    assert metrics.total == 4
    assert metrics.active == 2
    assert metrics.archived == 1
    assert metrics.by_status["active"] == 2
    assert metrics.by_health["green"] == 1


def test_task_and_raid_metrics_use_real_records() -> None:
    project_id = uuid4()
    tasks = [
        TaskOut(
            id=uuid4(),
            project_id=project_id,
            title="Open",
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.TODO,
            due_date=date.today() - timedelta(days=1),
            is_overdue=True,
        ),
        TaskOut(
            id=uuid4(),
            project_id=project_id,
            title="Done",
            priority=TaskPriority.LOW,
            status=TaskStatus.DONE,
            due_date=date.today() - timedelta(days=1),
            is_overdue=False,
        ),
    ]
    raid_items = [
        RaidOut(
            id=uuid4(),
            project_id=project_id,
            raid_type=RaidType.RISK,
            title="Critical risk",
            severity=Severity.CRITICAL,
            status=RaidStatus.OPEN,
            is_critical=True,
        ),
        RaidOut(
            id=uuid4(),
            project_id=project_id,
            raid_type=RaidType.ISSUE,
            title="Closed issue",
            severity=Severity.CRITICAL,
            status=RaidStatus.CLOSED,
            is_critical=False,
        ),
    ]

    task_metrics = compute_task_metrics(tasks)
    raid_metrics = compute_raid_metrics(raid_items)

    assert task_metrics.available is True
    assert task_metrics.open == 1
    assert task_metrics.overdue == 1
    assert raid_metrics.available is True
    assert raid_metrics.critical_open == 1


def test_dashboard_includes_upcoming_milestones() -> None:
    project = _project()
    milestones = [
        MilestoneOut(
            id=uuid4(),
            project_id=project.id,
            title="UAT start",
            due_date=date.today() + timedelta(days=7),
            status=MilestoneStatus.UPCOMING,
        ),
    ]
    process_records = [
        ProcessRecordOut(
            id=uuid4(),
            project_id=project.id,
            record_type=ProcessRecordType.GAP,
            title="Missing SOP",
            priority=ProcessPriority.HIGH,
            status=ProcessStatus.OPEN,
        ),
    ]
    dashboard = build_dashboard(
        [project],
        [],
        [],
        milestones,
        process_records,
        project_id=project.id,
    )
    assert dashboard.milestones.available is True
    assert len(dashboard.milestones.upcoming) == 1
    assert dashboard.milestones.upcoming[0]["title"] == "UAT start"
    assert dashboard.tasks.available is True
    assert dashboard.tasks.open == 0
    assert dashboard.process.available is True
    assert dashboard.process.open_high_impact == 1
    assert dashboard.commercial.available is True
    assert dashboard.commercial.pending_items == 0


def test_commercial_metrics_group_by_currency() -> None:
    summary = CommercialSummary(
        by_currency=[
            CurrencyTotals(
                currency="USD",
                po_value=Decimal("1000"),
                invoiced_amount=Decimal("400"),
                amount_paid=Decimal("100"),
                outstanding_amount=Decimal("300"),
                po_balance=Decimal("600"),
                utilisation_pct=40.0,
            ),
            CurrencyTotals(
                currency="INR",
                po_value=Decimal("50000"),
                invoiced_amount=Decimal("10000"),
                amount_paid=Decimal("0"),
                outstanding_amount=Decimal("10000"),
                po_balance=Decimal("40000"),
                utilisation_pct=20.0,
            ),
        ],
        pending_invoices=2,
        overdue_invoices=1,
        ageing=[],
        pending_items=[
            InvoiceOut(
                id=uuid4(),
                project_id=uuid4(),
                po_id=uuid4(),
                invoice_number="INV-1",
                amount=Decimal("300"),
                currency="USD",
                status=InvoiceStatus.SUBMITTED,
            ),
        ],
    )
    metrics = compute_commercial_metrics(summary)
    assert metrics.available is True
    assert metrics.pending_items == 2
    assert metrics.overdue_items == 1
    assert len(metrics.by_currency) == 2
    assert metrics.by_currency[0]["currency"] == "USD"
    assert metrics.by_currency[0]["outstanding_amount"] == "300"


def test_process_metrics_count_open_high_impact() -> None:
    project_id = uuid4()
    records = [
        ProcessRecordOut(
            id=uuid4(),
            project_id=project_id,
            record_type=ProcessRecordType.CAPA,
            title="High open",
            priority=ProcessPriority.CRITICAL,
            status=ProcessStatus.IN_PROGRESS,
        ),
        ProcessRecordOut(
            id=uuid4(),
            project_id=project_id,
            record_type=ProcessRecordType.LESSON,
            title="Closed high",
            priority=ProcessPriority.HIGH,
            status=ProcessStatus.CLOSED,
        ),
        ProcessRecordOut(
            id=uuid4(),
            project_id=project_id,
            record_type=ProcessRecordType.SOP,
            title="Low open",
            priority=ProcessPriority.LOW,
            status=ProcessStatus.OPEN,
        ),
    ]
    metrics = compute_process_metrics(records)
    assert metrics.open_high_impact == 1
