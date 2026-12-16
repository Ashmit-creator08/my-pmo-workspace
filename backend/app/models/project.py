from datetime import date, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ProjectStatus(str, Enum):
    PLANNING = "planning"
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ProjectHealth(str, Enum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"
    NOT_ASSESSED = "not_assessed"


class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    description: str | None = None
    objectives: str | None = None
    scope: str | None = None
    project_manager: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    status: ProjectStatus = ProjectStatus.PLANNING
    health: ProjectHealth = ProjectHealth.NOT_ASSESSED
    category: str | None = Field(default=None, max_length=120)
    stakeholders: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name is required")
        return cleaned


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    description: str | None = None
    objectives: str | None = None
    scope: str | None = None
    project_manager: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    status: ProjectStatus | None = None
    health: ProjectHealth | None = None
    category: str | None = Field(default=None, max_length=120)
    stakeholders: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name is required")
        return cleaned


class ProjectOut(ProjectBase):
    id: UUID
    owner_id: UUID
    archived_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProjectListResponse(BaseModel):
    items: list[ProjectOut]
    total: int


class ModuleMetric(BaseModel):
    available: bool = False
    message: str = "Not available until a later phase"


class TaskMetrics(ModuleMetric):
    open: int = 0
    overdue: int = 0


class RaidMetrics(ModuleMetric):
    critical_open: int = 0


class MilestoneMetrics(ModuleMetric):
    upcoming: list[dict[str, object]] = Field(default_factory=list)


class UpdateMetrics(ModuleMetric):
    recent_approved: list[dict[str, object]] = Field(default_factory=list)


class CommercialMetrics(ModuleMetric):
    pending_items: int = 0
    overdue_items: int = 0
    by_currency: list[dict[str, object]] = Field(default_factory=list)
    ageing: list[dict[str, object]] = Field(default_factory=list)


class DocumentMetrics(ModuleMetric):
    recent: list[dict[str, object]] = Field(default_factory=list)
    processing_alerts: int = 0
    pending_reviews: int = 0


class ProcessMetrics(ModuleMetric):
    open_high_impact: int = 0


class ProjectCountMetrics(BaseModel):
    total: int
    active: int
    archived: int
    by_status: dict[str, int]
    by_health: dict[str, int]


class DashboardScope(BaseModel):
    project_id: UUID | None = None
    include_archived: bool = False


class DashboardResponse(BaseModel):
    scope: DashboardScope
    projects: ProjectCountMetrics
    project_summaries: list[ProjectOut]
    tasks: TaskMetrics
    raid: RaidMetrics
    milestones: MilestoneMetrics
    process: ProcessMetrics
    updates: UpdateMetrics
    commercial: CommercialMetrics
    documents: DocumentMetrics
    last_updated_at: datetime | None = None
