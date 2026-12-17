"""Chunk + embed documents into pgvector with safe replace-on-reindex."""

from __future__ import annotations

from uuid import UUID, uuid4

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.models.documents import ProcessingStatus
from app.models.knowledge import IndexingStatus, ReindexResult
from app.pipelines.chunking import chunk_text
from app.pipelines.embed import embed_texts, embeddings_available
from app.pipelines.extractors import extract_text
from app.services import chunk_repository, document_service


def index_document(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    allow_mock_embeddings: bool = False,
) -> ReindexResult:
    """
    Replace chunks for a document: delete existing → chunk → embed → insert.
    On embed failure, leaves no partial active set and marks indexing failed.
    """
    document = document_service.get_document(user, document_id)

    if document.processing_status not in {
        ProcessingStatus.READY,
        ProcessingStatus.READY_PARTIAL,
    }:
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.SKIPPED.value,
            indexing_error="Document text is not ready for indexing",
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.SKIPPED,
            chunk_count=0,
            error="Document text is not ready for indexing",
        )

    text = (document.extracted_text or "").strip()
    if not text:
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.SKIPPED.value,
            indexing_error="No extracted text to index",
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.SKIPPED,
            chunk_count=0,
            error="No extracted text to index",
        )

    if not allow_mock_embeddings and not embeddings_available():
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error=(
                "No embedding provider available; install fastembed "
                "or set OPENAI_API_KEY"
            ),
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.FAILED,
            chunk_count=0,
            error=(
                "No embedding provider available; install fastembed "
                "or set OPENAI_API_KEY"
            ),
        )

    document_service.set_indexing_state(
        user,
        document_id,
        indexing_status=IndexingStatus.INDEXING.value,
        indexing_error=None,
    )

    # Rebuild section map when possible from stored text + extension.
    section_map = None
    try:
        extracted = extract_text(
            document.file_extension or "txt",
            text.encode("utf-8"),
        )
        if extracted.section_map:
            section_map = extracted.section_map
    except Exception:  # noqa: BLE001
        section_map = None

    chunks = chunk_text(text, section_map=section_map)
    if not chunks:
        chunk_repository.delete_chunks_for_document(document_id)
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error="Chunking produced zero chunks",
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.FAILED,
            chunk_count=0,
            error="Chunking produced zero chunks",
        )

    # Delete first so retries never leave a half-index marked complete.
    chunk_repository.delete_chunks_for_document(document_id)

    try:
        embeddings = embed_texts(
            [c.content for c in chunks],
            allow_mock=allow_mock_embeddings,
        )
    except Exception as exc:  # noqa: BLE001
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error=f"Embedding failed: {exc}",
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.FAILED,
            chunk_count=0,
            error=f"Embedding failed: {exc}",
        )

    rows = []
    for chunk, emb in zip(chunks, embeddings, strict=True):
        if not emb.vector:
            chunk_repository.delete_chunks_for_document(document_id)
            document_service.set_indexing_state(
                user,
                document_id,
                indexing_status=IndexingStatus.FAILED.value,
                indexing_error="Embedding returned empty vector",
                indexed_chunk_count=0,
            )
            return ReindexResult(
                document_id=document_id,
                indexing_status=IndexingStatus.FAILED,
                chunk_count=0,
                error="Embedding returned empty vector",
            )
        rows.append(
            {
                "id": str(uuid4()),
                "owner_id": str(user.id),
                "project_id": str(document.project_id),
                "document_id": str(document_id),
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "locator": chunk.locator,
                "locator_extra": chunk.locator_extra or {},
                "category": document.category.value,
                "embedding": emb.vector,
                "embedding_model": emb.model,
                "embedding_dimensions": emb.dimensions,
            },
        )

    try:
        chunk_repository.insert_chunks(rows)
    except Exception as exc:  # noqa: BLE001
        chunk_repository.delete_chunks_for_document(document_id)
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error=f"Chunk storage failed: {exc}",
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.FAILED,
            chunk_count=0,
            error=f"Chunk storage failed: {exc}",
        )

    document_service.set_indexing_state(
        user,
        document_id,
        indexing_status=IndexingStatus.INDEXED.value,
        indexing_error=None,
        indexed_chunk_count=len(rows),
        set_indexed_at=True,
    )
    return ReindexResult(
        document_id=document_id,
        indexing_status=IndexingStatus.INDEXED,
        chunk_count=len(rows),
        error=None,
    )


def reindex_document(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    allow_mock_embeddings: bool = False,
) -> ReindexResult:
    return index_document(
        user,
        document_id,
        allow_mock_embeddings=allow_mock_embeddings,
    )


def retry_indexing(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    allow_mock_embeddings: bool = False,
) -> ReindexResult:
    document = document_service.get_document(user, document_id)
    if document.indexing_status not in {
        IndexingStatus.FAILED.value,
        IndexingStatus.NOT_STARTED.value,
        IndexingStatus.SKIPPED.value,
        IndexingStatus.INDEXING.value,
    }:
        raise AppError(
            "retry_index_not_allowed",
            "Only failed, skipped, stuck, or not-started indexing can be retried",
            status_code=409,
        )
    return index_document(
        user,
        document_id,
        allow_mock_embeddings=allow_mock_embeddings,
    )


def supersede_document(
    user: AuthenticatedUser,
    *,
    older_document_id: UUID,
    newer_document_id: UUID,
) -> tuple[object, object]:
    """Mark older not current; ensure newer is current and linked."""
    older = document_service.get_document(user, older_document_id)
    newer = document_service.get_document(user, newer_document_id)
    if older.project_id != newer.project_id:
        raise AppError(
            "supersede_project_mismatch",
            "Documents must belong to the same project",
            status_code=400,
        )
    if older_document_id == newer_document_id:
        raise AppError(
            "supersede_same_document",
            "A document cannot supersede itself",
            status_code=400,
        )
    document_service.set_supersedes(
        user,
        newer_document_id,
        supersedes_id=older_document_id,
    )
    document_service.mark_document_not_current(user, older_document_id)
    return (
        document_service.get_document(user, older_document_id),
        document_service.get_document(user, newer_document_id),
    )
