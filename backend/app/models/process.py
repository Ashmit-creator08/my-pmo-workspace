from datetime import date, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ProcessRecordType(str, Enum):
    SOP = "sop"
    GAP = "gap"
    RCA = "rca"
    CAPA = "capa"
    IMPROVEMENT = "improvement"
    LESSON = "lesson"


class ProcessPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ProcessStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class ProcessRecordBase(BaseModel):
    project_id: UUID
    record_type: ProcessRecordType
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    priority: ProcessPriority = ProcessPriority.MEDIUM
    target_date: date | None = None
    status: ProcessStatus = ProcessStatus.OPEN
    notes: str | None = None
    document_reference: str | None = Field(default=None, max_length=500)
    linked_raid_id: UUID | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Process record title is required")
        return cleaned


class ProcessRecordCreate(ProcessRecordBase):
    pass


class ProcessRecordUpdate(BaseModel):
    project_id: UUID | None = None
    record_type: ProcessRecordType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    owner_name: str | None = Field(default=None, max_length=200)
    priority: ProcessPriority | None = None
    target_date: date | None = None
    status: ProcessStatus | None = None
    notes: str | None = None
    document_reference: str | None = Field(default=None, max_length=500)
    linked_raid_id: UUID | None = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Process record title is required")
        return cleaned


class ProcessRecordOut(ProcessRecordBase):
    id: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProcessRecordListResponse(BaseModel):
    items: list[ProcessRecordOut]
    total: int


class ProcessMetrics(BaseModel):
    available: bool = True
    message: str = "Open high-impact process items from process records"
    open_high_impact: int = 0
