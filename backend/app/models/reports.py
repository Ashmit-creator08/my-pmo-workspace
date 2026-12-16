from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ReportType(str, Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CONSOLIDATED = "consolidated"


class ReportStatus(str, Enum):
    DRAFT = "draft"
    FINAL = "final"


class ReportGenerateRequest(BaseModel):
    report_type: ReportType
    project_id: UUID | None = None
    period_start: date
    period_end: date
    title: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def validate_scope(self) -> "ReportGenerateRequest":
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        if self.report_type != ReportType.CONSOLIDATED and self.project_id is None:
            raise ValueError("project_id is required for weekly/monthly reports")
        if self.report_type == ReportType.CONSOLIDATED and self.project_id is not None:
            # Allow optional filter, but consolidated means multi-project by default
            pass
        return self


class ReportCommentaryUpdate(BaseModel):
    commentary_final: str = Field(min_length=1)
    status: ReportStatus | None = None


class ReportOut(BaseModel):
    id: UUID
    owner_id: UUID
    project_id: UUID | None = None
    report_type: ReportType
    title: str
    period_start: date
    period_end: date
    generated_at: datetime | None = None
    fact_snapshot: dict[str, Any] = Field(default_factory=dict)
    gaps: list[str] = Field(default_factory=list)
    commentary_draft: str | None = None
    commentary_final: str | None = None
    status: ReportStatus = ReportStatus.DRAFT
    storage_bucket: str = "generated-reports"
    storage_path: str | None = None
    pdf_byte_size: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ReportListResponse(BaseModel):
    items: list[ReportOut]
    total: int


class ReportDownloadResponse(BaseModel):
    report_id: UUID
    url: str
    expires_in: int
