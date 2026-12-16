"""Document ingestion orchestration: extract → candidates → status."""

from __future__ import annotations

from uuid import UUID

from app.core.security import AuthenticatedUser
from app.models.documents import ProcessingStatus
from app.pipelines.candidates import propose_candidates
from app.pipelines.extractors import extract_text
from app.services import document_service, extraction_service


def process_document(user: AuthenticatedUser, document_id: UUID) -> None:
    document = document_service.get_document(user, document_id)
    document_service.mark_processing(user, document_id)

    try:
        if document.source_kind.value == "manual":
            data = (document.extracted_text or "").encode("utf-8")
            result = extract_text("txt", data)
            # Prefer stored manual body if already present.
            if document.extracted_text:
                result.text = document.extracted_text
                result.unsupported_reason = None
                result.partial = False
                result.locators = ["manual:body"]
        else:
            data = document_service.download_bytes(user, document_id)
            result = extract_text(document.file_extension, data)

        # Clear prior pending candidates on reprocess.
        extraction_service.delete_pending_for_document(user, document_id)

        existing_hashes = extraction_service.list_approved_hashes(
            user,
            project_id=document.project_id,
        )
        proposals = propose_candidates(
            result.text,
            default_locator=result.locators[0] if result.locators else None,
            section_map=getattr(result, "section_map", None),
            existing_hashes=existing_hashes,
        )
        for proposal in proposals:
            extraction_service.create_candidate(
                user,
                document_id=document_id,
                project_id=document.project_id,
                entity_type=proposal.entity_type,
                title=proposal.title,
                payload=proposal.payload,
                source_locator=proposal.source_locator,
                confidence=proposal.confidence,
            )

        ocr_note = " OCR used." if getattr(result, "ocr_used", False) else ""

        if result.unsupported_reason and not result.text:
            document_service.mark_ready_or_failed(
                user,
                document_id,
                status=ProcessingStatus.FAILED,
                extracted_text=None,
                unsupported_reason=result.unsupported_reason,
                processing_message=result.unsupported_reason,
                error_code="extraction_unsupported",
                error_message=result.unsupported_reason,
            )
            return

        if result.partial or result.unsupported_reason:
            document_service.mark_ready_or_failed(
                user,
                document_id,
                status=ProcessingStatus.READY_PARTIAL,
                extracted_text=result.text or None,
                unsupported_reason=result.unsupported_reason,
                processing_message=(
                    (result.unsupported_reason or "Partial extraction completed")
                    + ocr_note
                ),
            )
            _try_index(user, document_id)
            return

        document_service.mark_ready_or_failed(
            user,
            document_id,
            status=ProcessingStatus.READY,
            extracted_text=result.text,
            unsupported_reason=None,
            processing_message=(
                (
                    f"Extracted text and {len(proposals)} candidate(s) for review"
                    if proposals
                    else "Extracted text; no structured candidates detected"
                )
                + ocr_note
            ),
        )
        _try_index(user, document_id)
    except Exception as exc:  # noqa: BLE001
        document_service.mark_ready_or_failed(
            user,
            document_id,
            status=ProcessingStatus.FAILED,
            extracted_text=None,
            unsupported_reason=None,
            processing_message=None,
            error_code="processing_failed",
            error_message=str(exc),
        )


def _try_index(user: AuthenticatedUser, document_id: UUID) -> None:
    """Index after extraction; failures are recorded without hiding extract status."""
    from app.services import indexing_service

    try:
        indexing_service.index_document(user, document_id)
    except Exception:  # noqa: BLE001
        # index_document already marks indexing_status=failed for expected paths;
        # catch unexpected errors so extraction success is preserved.
        try:
            from app.models.knowledge import IndexingStatus

            document_service.set_indexing_state(
                user,
                document_id,
                indexing_status=IndexingStatus.FAILED.value,
                indexing_error="Unexpected indexing failure",
                indexed_chunk_count=0,
            )
        except Exception:  # noqa: BLE001
            pass


def retry_document(user: AuthenticatedUser, document_id: UUID) -> None:
    document = document_service.get_document(user, document_id)
    if document.processing_status not in {
        ProcessingStatus.FAILED,
        ProcessingStatus.READY_PARTIAL,
        ProcessingStatus.PENDING,
    }:
        # Safe retries only for failed/partial/pending states.
        from app.core.errors import AppError

        raise AppError(
            "retry_not_allowed",
            "Only failed, partial, or pending documents can be retried",
            status_code=409,
        )
    document_service.increment_retry(user, document_id)
    process_document(user, document_id)
