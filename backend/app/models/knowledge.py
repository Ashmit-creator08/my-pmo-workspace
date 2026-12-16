from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class IndexingStatus(str, Enum):
    NOT_STARTED = "not_started"
    INDEXING = "indexing"
    INDEXED = "indexed"
    FAILED = "failed"
    SKIPPED = "skipped"


class KnowledgeSearchRequest(BaseModel):
    project_id: UUID
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=20)
    document_id: UUID | None = None
    current_only: bool = True


class Citation(BaseModel):
    document_id: UUID
    filename: str
    category: str | None = None
    locator: str
    chunk_id: UUID
    chunk_index: int
    project_id: UUID


class KnowledgeHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    project_id: UUID
    chunk_index: int
    content_preview: str
    score: float
    match_type: str  # semantic | keyword | hybrid
    citation: Citation


class KnowledgeSearchResponse(BaseModel):
    project_id: UUID
    query: str
    hits: list[KnowledgeHit]
    total: int
    evidence_found: bool
    message: str | None = None


class ReindexResult(BaseModel):
    document_id: UUID
    indexing_status: IndexingStatus
    chunk_count: int
    error: str | None = None


class SupersedeRequest(BaseModel):
    """Mark an older document as superseded by a newer indexed document."""

    newer_document_id: UUID
