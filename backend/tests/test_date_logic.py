from datetime import date, timedelta
from uuid import uuid4

from app.models.task_raid import (
    RaidOut,
    RaidStatus,
    RaidType,
    Severity,
    TaskOut,
    TaskPriority,
    TaskStatus,
)
from app.services.date_logic import (
    is_raid_critical_open,
    is_raid_overdue,
    is_task_open,
    is_task_overdue,
)


def test_task_overdue_when_due_yesterday_and_open() -> None:
    task = TaskOut(
        id=uuid4(),
        project_id=uuid4(),
        title="Follow up",
        priority=TaskPriority.HIGH,
        status=TaskStatus.TODO,
        due_date=date.today() - timedelta(days=1),
    )
    assert is_task_open(task) is True
    assert is_task_overdue(task) is True


def test_completed_task_is_not_overdue() -> None:
    task = TaskOut(
        id=uuid4(),
        project_id=uuid4(),
        title="Done work",
        priority=TaskPriority.MEDIUM,
        status=TaskStatus.DONE,
        due_date=date.today() - timedelta(days=3),
    )
    assert is_task_overdue(task) is False


def test_critical_open_risk_detected() -> None:
    item = RaidOut(
        id=uuid4(),
        project_id=uuid4(),
        raid_type=RaidType.RISK,
        title="Vendor delay",
        severity=Severity.CRITICAL,
        status=RaidStatus.OPEN,
    )
    assert is_raid_critical_open(item) is True


def test_critical_assumption_not_counted_as_critical_open() -> None:
    item = RaidOut(
        id=uuid4(),
        project_id=uuid4(),
        raid_type=RaidType.ASSUMPTION,
        title="Budget holds",
        severity=Severity.CRITICAL,
        status=RaidStatus.OPEN,
    )
    assert is_raid_critical_open(item) is False


def test_raid_overdue_open_item() -> None:
    item = RaidOut(
        id=uuid4(),
        project_id=uuid4(),
        raid_type=RaidType.ISSUE,
        title="Access blocked",
        severity=Severity.HIGH,
        status=RaidStatus.IN_PROGRESS,
        target_resolution_date=date.today() - timedelta(days=2),
    )
    assert is_raid_overdue(item) is True
