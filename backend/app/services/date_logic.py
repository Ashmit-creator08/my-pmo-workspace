from datetime import date

from app.models.task_raid import (
    RaidOut,
    RaidStatus,
    RaidType,
    Severity,
    TaskOut,
    TaskStatus,
)

CLOSED_TASK_STATUSES = {TaskStatus.DONE, TaskStatus.CANCELLED}
CLOSED_RAID_STATUSES = {RaidStatus.MITIGATED, RaidStatus.CLOSED}
CRITICAL_RAID_TYPES = {RaidType.RISK, RaidType.ISSUE}


def is_task_overdue(task: TaskOut, *, today: date | None = None) -> bool:
    as_of = today or date.today()
    if task.due_date is None:
        return False
    if task.status in CLOSED_TASK_STATUSES:
        return False
    return task.due_date < as_of


def is_task_open(task: TaskOut) -> bool:
    return task.status not in CLOSED_TASK_STATUSES


def is_raid_critical_open(item: RaidOut) -> bool:
    if item.raid_type not in CRITICAL_RAID_TYPES:
        return False
    if item.severity != Severity.CRITICAL:
        return False
    return item.status not in CLOSED_RAID_STATUSES


def is_raid_overdue(item: RaidOut, *, today: date | None = None) -> bool:
    as_of = today or date.today()
    if item.target_resolution_date is None:
        return False
    if item.status in CLOSED_RAID_STATUSES:
        return False
    return item.target_resolution_date < as_of
