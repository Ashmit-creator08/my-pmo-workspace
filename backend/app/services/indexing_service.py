"""Chunk + embed documents into pgvector with safe replace-on-reindex."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.models.documents import ProcessingStatus
from app.models.knowledge import IndexingStatus, ReindexResult
from app.pipelines.chunking import chunk_text
from app.pipelines.embed import embed_texts, embeddings_available
from app.services import chunk_repository, document_service

logger = logging.getLogger(__name__)

# Free-tier safety: large calendars can hang the web worker mid-embed.
MAX_CHUNKS = 48
EMBED_BATCH_SIZE = 4
INSERT_BATCH_SIZE = 8
STUCK_INDEXING_AFTER = timedelta(minutes=5)


def recover_stuck_indexing(
    user: AuthenticatedUser,
    document_id: UUID | None = None,
) -> int:
    """Mark timed-out 'indexing' docs as failed so Re-index works again."""
    docs = document_service.list_documents(user)
    recovered = 0
    cutoff = datetime.now(UTC) - STUCK_INDEXING_AFTER
    for doc in docs:
        if document_id is not None and doc.id != document_id:
            continue
        if doc.indexing_status != IndexingStatus.INDEXING.value:
            continue
        updated = doc.updated_at
        if updated is None:
            continue
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
        if updated > cutoff:
            continue
        document_service.set_indexing_state(
            user,
            doc.id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error=(
                "Indexing timed out or was interrupted. Click Re-index to retry."
            ),
            indexed_chunk_count=0,
        )
        recovered += 1
    return recovered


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

    try:
        return _index_document_body(
            user,
            document_id,
            document=document,
            text=text,
            allow_mock_embeddings=allow_mock_embeddings,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("index_document_failed document_id=%s", document_id)
        chunk_repository.delete_chunks_for_document(document_id)
        message = f"Indexing failed: {exc}"
        document_service.set_indexing_state(
            user,
            document_id,
            indexing_status=IndexingStatus.FAILED.value,
            indexing_error=message[:500],
            indexed_chunk_count=0,
        )
        return ReindexResult(
            document_id=document_id,
            indexing_status=IndexingStatus.FAILED,
            chunk_count=0,
            error=message[:500],
        )


def _index_document_body(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    document: object,
    text: str,
    allow_mock_embeddings: bool,
) -> ReindexResult:
    # Prefer locators already present in extracted text; do not re-parse binary.
    chunks = chunk_text(text, section_map=None)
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

    truncated = False
    if len(chunks) > MAX_CHUNKS:
        chunks = chunks[:MAX_CHUNKS]
        truncated = True
        for index, chunk in enumerate(chunks):
            chunk.chunk_index = index

    # Delete first so retries never leave a half-index marked complete.
    chunk_repository.delete_chunks_for_document(document_id)

    embeddings = []
    contents = [c.content for c in chunks]
    for start in range(0, len(contents), EMBED_BATCH_SIZE):
        batch = contents[start : start + EMBED_BATCH_SIZE]
        embeddings.extend(
            embed_texts(batch, allow_mock=allow_mock_embeddings),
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
                "project_id": str(document.project_id),  # type: ignore[attr-defined]
                "document_id": str(document_id),
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "locator": chunk.locator,
                "locator_extra": chunk.locator_extra or {},
                "category": document.category.value,  # type: ignore[attr-defined]
                "embedding": emb.vector,
                "embedding_model": emb.model,
                "embedding_dimensions": emb.dimensions,
            },
        )

    for start in range(0, len(rows), INSERT_BATCH_SIZE):
        chunk_repository.insert_chunks(rows[start : start + INSERT_BATCH_SIZE])

    note = None
    if truncated:
        note = (
            f"Indexed first {MAX_CHUNKS} chunks only "
            "(file was large for free-tier indexing)."
        )

    document_service.set_indexing_state(
        user,
        document_id,
        indexing_status=IndexingStatus.INDEXED.value,
        indexing_error=note,
        indexed_chunk_count=len(rows),
        set_indexed_at=True,
    )
    return ReindexResult(
        document_id=document_id,
        indexing_status=IndexingStatus.INDEXED,
        chunk_count=len(rows),
        error=note,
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
