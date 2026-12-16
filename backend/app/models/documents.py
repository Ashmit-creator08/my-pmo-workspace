from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class DocumentCategory(str, Enum):
    PROJECT_STATUS = "project_status"
    MEETING_MINUTES = "meeting_minutes"
    PROJECT_PLAN = "project_plan"
    SOW_CONTRACT = "sow_contract"
    BRD_REQUIREMENTS = "brd_requirements"
    RISK_REGISTER = "risk_register"
    FINANCIAL_COMMERCIAL = "financial_commercial"
    INVOICE_PO = "invoice_po"
    SOP = "sop"
    TECHNICAL_DOCUMENT = "technical_document"
    OTHER = "other"


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    READY_PARTIAL = "ready_partial"


class SourceKind(str, Enum):
    UPLOAD = "upload"
    MANUAL = "manual"


class CandidateEntityType(str, Enum):
    TASK = "task"
    RISK = "risk"
    ISSUE = "issue"
    ASSUMPTION = "assumption"
    DEPENDENCY = "dependency"
    MILESTONE = "milestone"
    DECISION = "decision"
    ACTION_ITEM = "action_item"
    NOTE = "note"
    COMMERCIAL = "commercial"
    INVOICE = "invoice"
    PROJECT_UPDATE = "project_update"
    PROCESS_OBSERVATION = "process_observation"


class CandidateStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"


class DocumentOut(BaseModel):
    id: UUID
    owner_id: UUID
    project_id: UUID
    category: DocumentCategory
    description: str | None = None
    original_filename: str
    content_type: str
    file_extension: str
    byte_size: int
    storage_bucket: str
    storage_path: str
    source_kind: SourceKind = SourceKind.UPLOAD
    processing_status: ProcessingStatus
    processing_message: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    extracted_text: str | None = None
    extraction_unsupported_reason: str | None = None
    retry_count: int = 0
    is_current: bool = True
    supersedes_id: UUID | None = None
    indexing_status: str = "not_started"
    indexing_error: str | None = None
    indexed_chunk_count: int = 0
    indexed_at: datetime | None = None
    processed_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    pending_candidates: int = 0


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int


class ManualUpdateCreate(BaseModel):
    project_id: UUID
    category: DocumentCategory
    title: str | None = Field(default=None, max_length=300)
    body: str = Field(min_length=1)
    description: str | None = None

    @field_validator("body")
    @classmethod
    def body_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Manual update body is required")
        return cleaned


class ManualUpdateOut(BaseModel):
    id: UUID
    owner_id: UUID
    project_id: UUID
    document_id: UUID | None = None
    category: DocumentCategory
    title: str | None = None
    body: str
    processing_status: ProcessingStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ManualUpdateListResponse(BaseModel):
    items: list[ManualUpdateOut]
    total: int


class ExtractionCandidateOut(BaseModel):
    id: UUID
    document_id: UUID
    project_id: UUID
    owner_id: UUID
    entity_type: CandidateEntityType
    title: str
    payload: dict[str, Any] = Field(default_factory=dict)
    source_locator: str | None = None
    confidence: str | None = None
    status: CandidateStatus
    review_notes: str | None = None
    approved_entity_id: UUID | None = None
    approved_entity_table: str | None = None
    content_hash: str | None = None
    possible_duplicate_id: UUID | None = None
    possible_duplicate_table: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    reviewed_at: datetime | None = None


class ExtractionCandidateListResponse(BaseModel):
    items: list[ExtractionCandidateOut]
    total: int


class ExtractionCandidateUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    entity_type: CandidateEntityType | None = None
    payload: dict[str, Any] | None = None
    source_locator: str | None = None
    review_notes: str | None = None


class ApproveCandidateRequest(BaseModel):
    edits: ExtractionCandidateUpdate | None = None
    link_existing_id: UUID | None = None
    link_existing_table: str | None = None
    force_create: bool = False


class SignedUrlResponse(BaseModel):
    document_id: UUID
    url: str
    expires_in: int


class UploadResult(BaseModel):
    items: list[DocumentOut]
    errors: list[dict[str, str]] = Field(default_factory=list)
