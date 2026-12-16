from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.models.documents import DocumentListResponse, DocumentOut
from app.models.knowledge import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ReindexResult,
    SupersedeRequest,
)
from app.services import document_service, indexing_service, rag_service

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> KnowledgeSearchResponse:
    return rag_service.retrieve(user, payload)


@router.get("/documents", response_model=DocumentListResponse)
def list_knowledge_documents(
    project_id: UUID | None = Query(default=None),
    indexing_status: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentListResponse:
    items = document_service.list_documents(user, project_id=project_id)
    if indexing_status:
        items = [d for d in items if d.indexing_status == indexing_status]
    return DocumentListResponse(items=items, total=len(items))


@router.post(
    "/documents/{document_id}/reindex",
    response_model=ReindexResult,
)
def reindex_document(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReindexResult:
    return indexing_service.reindex_document(user, document_id)


@router.post(
    "/documents/{document_id}/retry-index",
    response_model=ReindexResult,
)
def retry_index_document(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReindexResult:
    return indexing_service.retry_indexing(user, document_id)


@router.post(
    "/documents/{older_document_id}/supersede",
    response_model=dict,
)
def supersede_document(
    older_document_id: UUID,
    payload: SupersedeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, DocumentOut]:
    older, newer = indexing_service.supersede_document(
        user,
        older_document_id=older_document_id,
        newer_document_id=payload.newer_document_id,
    )
    return {"older": older, "newer": newer}
