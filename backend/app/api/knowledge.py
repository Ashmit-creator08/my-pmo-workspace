import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.models.documents import DocumentListResponse, DocumentOut
from app.models.knowledge import (
    IndexingStatus,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ReindexResult,
    SupersedeRequest,
)
from app.services import document_service, indexing_service, rag_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _run_index_in_background(
    *,
    user_id: str,
    email: str | None,
    document_id: str,
) -> None:
    user = AuthenticatedUser(
        id=UUID(user_id),
        email=email,
        role="authenticated",
        raw_claims={"sub": user_id},
    )
    try:
        indexing_service.index_document(user, UUID(document_id))
    except Exception:  # noqa: BLE001
        logger.exception("background_index_failed document_id=%s", document_id)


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
    indexing_service.recover_stuck_indexing(user)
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
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReindexResult:
    indexing_service.recover_stuck_indexing(user, document_id=document_id)
    document_service.get_document(user, document_id)
    document_service.set_indexing_state(
        user,
        document_id,
        indexing_status=IndexingStatus.INDEXING.value,
        indexing_error=None,
    )
    background_tasks.add_task(
        _run_index_in_background,
        user_id=str(user.id),
        email=user.email,
        document_id=str(document_id),
    )
    return ReindexResult(
        document_id=document_id,
        indexing_status=IndexingStatus.INDEXING,
        chunk_count=0,
        error="Indexing started in the background. Refresh in a few seconds.",
    )


@router.post(
    "/documents/{document_id}/retry-index",
    response_model=ReindexResult,
)
def retry_index_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ReindexResult:
    indexing_service.recover_stuck_indexing(user, document_id=document_id)
    document = document_service.get_document(user, document_id)
    if document.indexing_status not in {
        IndexingStatus.FAILED.value,
        IndexingStatus.NOT_STARTED.value,
        IndexingStatus.SKIPPED.value,
        IndexingStatus.INDEXING.value,
    }:
        from app.core.errors import AppError

        raise AppError(
            "retry_index_not_allowed",
            "Only failed, skipped, stuck, or not-started indexing can be retried",
            status_code=409,
        )
    document_service.set_indexing_state(
        user,
        document_id,
        indexing_status=IndexingStatus.INDEXING.value,
        indexing_error=None,
    )
    background_tasks.add_task(
        _run_index_in_background,
        user_id=str(user.id),
        email=user.email,
        document_id=str(document_id),
    )
    return ReindexResult(
        document_id=document_id,
        indexing_status=IndexingStatus.INDEXING,
        chunk_count=0,
        error="Indexing started in the background. Refresh in a few seconds.",
    )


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
