from datetime import date, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"


class RaidType(str, Enum):
    RISK = "risk"
    ASSUMPTION = "assumption"
    ISSUE = "issue"
    DEPENDENCY = "dependency"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Probability(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RaidStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    MITIGATED = "mitigated"
    CLOSED = "closed"


class MilestoneStatus(str, Enum):
    UPCOMING = "upcoming"
    COMPLETED = "completed"
    MISSED = "missed"


class TaskBase(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.TODO
    start_date: date | None = None
    due_date: date | None = None
    completion_date: date | None = None
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task title is required")
        return cleaned


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    project_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    start_date: date | None = None
    due_date: date | None = None
    completion_date: date | None = None
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task title is required")
        return cleaned


class TaskOut(TaskBase):
    id: UUID
    is_overdue: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TaskListResponse(BaseModel):
    items: list[TaskOut]
    total: int


class RaidBase(BaseModel):
    project_id: UUID
    raid_type: RaidType
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    severity: Severity = Severity.MEDIUM
    probability: Probability | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    identified_date: date | None = None
    target_resolution_date: date | None = None
    mitigation_plan: str | None = None
    status: RaidStatus = RaidStatus.OPEN
    comments: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("RAID title is required")
        return cleaned


class RaidCreate(RaidBase):
    pass


class RaidUpdate(BaseModel):
    project_id: UUID | None = None
    raid_type: RaidType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    severity: Severity | None = None
    probability: Probability | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    identified_date: date | None = None
    target_resolution_date: date | None = None
    mitigation_plan: str | None = None
    status: RaidStatus | None = None
    comments: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("RAID title is required")
        return cleaned


class RaidOut(RaidBase):
    id: UUID
    is_critical: bool = False
    is_overdue: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RaidListResponse(BaseModel):
    items: list[RaidOut]
    total: int


class MilestoneBase(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=300)
    due_date: date | None = None
    status: MilestoneStatus = MilestoneStatus.UPCOMING
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Milestone title is required")
        return cleaned


class MilestoneCreate(MilestoneBase):
    pass


class MilestoneUpdate(BaseModel):
    project_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    due_date: date | None = None
    status: MilestoneStatus | None = None
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Milestone title is required")
        return cleaned


class MilestoneOut(MilestoneBase):
    id: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MilestoneListResponse(BaseModel):
    items: list[MilestoneOut]
    total: int
