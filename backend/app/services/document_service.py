from typing import Any
from uuid import UUID, uuid4

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.documents import (
    DocumentCategory,
    DocumentOut,
    ManualUpdateCreate,
    ManualUpdateOut,
    ProcessingStatus,
    SourceKind,
    UploadResult,
)
from app.services import project_service
from app.services.file_validation import ValidatedUpload, validate_upload
from app.services.serialization import now_iso, serialize_payload

STORAGE_BUCKET = "project-documents"

DOCUMENT_COLUMNS = (
    "id, owner_id, project_id, category, description, original_filename, "
    "content_type, file_extension, byte_size, storage_bucket, storage_path, "
    "source_kind, processing_status, processing_message, error_code, "
    "error_message, extracted_text, extraction_unsupported_reason, retry_count, "
    "is_current, supersedes_id, indexing_status, indexing_error, "
    "indexed_chunk_count, indexed_at, processed_at, created_at, updated_at"
)
MANUAL_COLUMNS = (
    "id, owner_id, project_id, document_id, category, title, body, "
    "processing_status, created_at, updated_at"
)


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_document(row: dict[str, Any], pending_candidates: int = 0) -> DocumentOut:
    return DocumentOut.model_validate(
        {**row, "pending_candidates": pending_candidates},
    )


def _to_manual(row: dict[str, Any]) -> ManualUpdateOut:
    return ManualUpdateOut.model_validate(row)


def _count_pending_candidates(document_id: UUID) -> int:
    client = require_supabase_client()
    rows = (
        client.table("extraction_candidates")
        .select("id")
        .eq("document_id", str(document_id))
        .eq("status", "pending")
        .execute()
        .data
        or []
    )
    return len(rows)


def list_documents(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    status: str | None = None,
    category: str | None = None,
) -> list[DocumentOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("documents")
            .select(DOCUMENT_COLUMNS)
            .eq("project_id", str(project_id))
            .eq("owner_id", str(user.id))
            .order("created_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("documents")
            .select(DOCUMENT_COLUMNS)
            .eq("owner_id", str(user.id))
            .in_("project_id", project_ids)
            .order("created_at", desc=True)
        )
    if status:
        builder = builder.eq("processing_status", status)
    if category:
        builder = builder.eq("category", category)
    rows = builder.execute().data or []
    return [
        _to_document(row, _count_pending_candidates(UUID(row["id"])))
        for row in rows
    ]


def get_document(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
    client = require_supabase_client()
    rows = (
        client.table("documents")
        .select(DOCUMENT_COLUMNS)
        .eq("id", str(document_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("document_not_found", "Document not found", status_code=404)
    document = _to_document(rows[0], _count_pending_candidates(document_id))
    if document.owner_id != user.id:
        raise AppError("document_forbidden", "Document not found", status_code=404)
    project_service.assert_project_owned(user, document.project_id)
    return document


def _storage_path(
    user_id: UUID,
    project_id: UUID,
    document_id: UUID,
    filename: str,
) -> str:
    safe = filename.replace("/", "_").replace("\\", "_")
    return f"{user_id}/{project_id}/{document_id}/{safe}"


def _upload_to_storage(path: str, data: bytes, content_type: str) -> None:
    client = require_supabase_client()
    try:
        client.storage.from_(STORAGE_BUCKET).upload(
            path,
            data,
            file_options={
                "content-type": content_type,
                "upsert": "false",
            },
        )
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "storage_upload_failed",
            f"Failed to store file in private storage: {exc}",
            status_code=502,
        ) from exc


def create_upload(
    user: AuthenticatedUser,
    *,
    project_id: UUID,
    category: DocumentCategory,
    description: str | None,
    validated: ValidatedUpload,
) -> DocumentOut:
    project_service.assert_project_owned(user, project_id)
    client = require_supabase_client()
    document_id = uuid4()
    path = _storage_path(user.id, project_id, document_id, validated.filename)
    now = now_iso()
    row = {
        "id": str(document_id),
        "owner_id": str(user.id),
        "project_id": str(project_id),
        "category": category.value,
        "description": description,
        "original_filename": validated.filename,
        "content_type": validated.content_type,
        "file_extension": validated.extension,
        "byte_size": validated.size,
        "storage_bucket": STORAGE_BUCKET,
        "storage_path": path,
        "source_kind": SourceKind.UPLOAD.value,
        "processing_status": ProcessingStatus.PENDING.value,
        "created_at": now,
        "updated_at": now,
    }
    created = client.table("documents").insert(row).execute()
    if not created.data:
        raise AppError(
            "document_create_failed",
            "Failed to create document metadata",
            status_code=500,
        )
    try:
        _upload_to_storage(path, validated.data, validated.content_type)
    except AppError:
        client.table("documents").delete().eq("id", str(document_id)).execute()
        raise
    return get_document(user, document_id)


def upload_files(
    user: AuthenticatedUser,
    *,
    project_id: UUID,
    category: DocumentCategory,
    description: str | None,
    files: list[tuple[str, str | None, bytes]],
) -> UploadResult:
    items: list[DocumentOut] = []
    errors: list[dict[str, str]] = []
    for filename, content_type, data in files:
        try:
            validated = validate_upload(
                filename=filename,
                content_type=content_type,
                data=data,
            )
            document = create_upload(
                user,
                project_id=project_id,
                category=category,
                description=description,
                validated=validated,
            )
            from app.pipelines.ingestion import process_document

            process_document(user, document.id)
            items.append(get_document(user, document.id))
        except AppError as exc:
            errors.append(
                {
                    "filename": filename,
                    "code": exc.code,
                    "message": exc.message,
                },
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(
                {
                    "filename": filename,
                    "code": "upload_failed",
                    "message": str(exc),
                },
            )
    return UploadResult(items=items, errors=errors)


def create_manual_update(
    user: AuthenticatedUser,
    payload: ManualUpdateCreate,
) -> tuple[ManualUpdateOut, DocumentOut]:
    project_service.assert_project_owned(user, payload.project_id)
    client = require_supabase_client()
    document_id = uuid4()
    filename = "manual-update.txt"
    path = _storage_path(user.id, payload.project_id, document_id, filename)
    body_bytes = payload.body.encode("utf-8")
    now = now_iso()
    doc_row = {
        "id": str(document_id),
        "owner_id": str(user.id),
        "project_id": str(payload.project_id),
        "category": payload.category.value,
        "description": payload.description or payload.title,
        "original_filename": filename,
        "content_type": "text/plain",
        "file_extension": "txt",
        "byte_size": len(body_bytes),
        "storage_bucket": STORAGE_BUCKET,
        "storage_path": path,
        "source_kind": SourceKind.MANUAL.value,
        "processing_status": ProcessingStatus.PENDING.value,
        "extracted_text": payload.body,
        "created_at": now,
        "updated_at": now,
    }
    created_doc = client.table("documents").insert(doc_row).execute()
    if not created_doc.data:
        raise AppError(
            "document_create_failed",
            "Failed to create manual document",
            status_code=500,
        )
    try:
        _upload_to_storage(path, body_bytes, "text/plain")
    except AppError:
        client.table("documents").delete().eq("id", str(document_id)).execute()
        raise

    manual_row = {
        "owner_id": str(user.id),
        "project_id": str(payload.project_id),
        "document_id": str(document_id),
        "category": payload.category.value,
        "title": payload.title,
        "body": payload.body,
        "processing_status": ProcessingStatus.PENDING.value,
        "created_at": now,
        "updated_at": now,
    }
    created_manual = client.table("manual_updates").insert(manual_row).execute()
    if not created_manual.data:
        raise AppError(
            "manual_update_failed",
            "Failed to create manual update",
            status_code=500,
        )

    from app.pipelines.ingestion import process_document

    process_document(user, document_id)
    document = get_document(user, document_id)
    client.table("manual_updates").update(
        {
            "processing_status": document.processing_status.value,
            "updated_at": now_iso(),
        },
    ).eq("id", created_manual.data[0]["id"]).execute()
    manual = _to_manual(
        {
            **created_manual.data[0],
            "processing_status": document.processing_status.value,
        },
    )
    return manual, document


def list_manual_updates(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> list[ManualUpdateOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("manual_updates")
            .select(MANUAL_COLUMNS)
            .eq("project_id", str(project_id))
            .eq("owner_id", str(user.id))
            .order("created_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("manual_updates")
            .select(MANUAL_COLUMNS)
            .eq("owner_id", str(user.id))
            .in_("project_id", project_ids)
            .order("created_at", desc=True)
        )
    rows = builder.execute().data or []
    return [_to_manual(row) for row in rows]


def create_signed_url(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    expires_in: int = 3600,
) -> str:
    document = get_document(user, document_id)
    client = require_supabase_client()
    try:
        result = client.storage.from_(STORAGE_BUCKET).create_signed_url(
            document.storage_path,
            expires_in,
        )
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "signed_url_failed",
            f"Failed to create signed URL: {exc}",
            status_code=502,
        ) from exc
    url = None
    if isinstance(result, dict):
        url = (
            result.get("signedURL")
            or result.get("signedUrl")
            or result.get("signed_url")
        )
    else:
        url = getattr(result, "signed_url", None) or getattr(
            result,
            "signedURL",
            None,
        )
    if not url:
        raise AppError(
            "signed_url_failed",
            "Storage did not return a signed URL",
            status_code=502,
        )
    return str(url)


def download_bytes(user: AuthenticatedUser, document_id: UUID) -> bytes:
    document = get_document(user, document_id)
    client = require_supabase_client()
    try:
        data = client.storage.from_(STORAGE_BUCKET).download(document.storage_path)
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "storage_download_failed",
            f"Failed to download original file: {exc}",
            status_code=502,
        ) from exc
    if isinstance(data, bytes):
        return data
    return bytes(data)


def mark_processing(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
    get_document(user, document_id)
    client = require_supabase_client()
    updated = (
        client.table("documents")
        .update(
            {
                "processing_status": ProcessingStatus.PROCESSING.value,
                "error_code": None,
                "error_message": None,
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to mark document processing",
            status_code=500,
        )
    return get_document(user, document_id)


def mark_ready_or_failed(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    status: ProcessingStatus,
    extracted_text: str | None,
    unsupported_reason: str | None,
    processing_message: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> DocumentOut:
    get_document(user, document_id)
    client = require_supabase_client()
    patch = serialize_payload(
        {
            "processing_status": status,
            "extracted_text": extracted_text,
            "extraction_unsupported_reason": unsupported_reason,
            "processing_message": processing_message,
            "error_code": error_code,
            "error_message": error_message,
            "processed_at": now_iso(),
            "updated_at": now_iso(),
        },
    )
    updated = (
        client.table("documents")
        .update(patch)
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to update document status",
            status_code=500,
        )
    return get_document(user, document_id)


def increment_retry(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
    document = get_document(user, document_id)
    client = require_supabase_client()
    updated = (
        client.table("documents")
        .update(
            {
                "retry_count": document.retry_count + 1,
                "processing_status": ProcessingStatus.PENDING.value,
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to increment retry count",
            status_code=500,
        )
    return get_document(user, document_id)


def set_indexing_state(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    indexing_status: str,
    indexing_error: str | None = None,
    indexed_chunk_count: int | None = None,
    set_indexed_at: bool = False,
) -> DocumentOut:
    get_document(user, document_id)
    client = require_supabase_client()
    patch: dict[str, Any] = {
        "indexing_status": indexing_status,
        "indexing_error": indexing_error,
        "updated_at": now_iso(),
    }
    if indexed_chunk_count is not None:
        patch["indexed_chunk_count"] = indexed_chunk_count
    if set_indexed_at:
        patch["indexed_at"] = now_iso()
    elif indexing_status in {"failed", "not_started", "skipped", "indexing"}:
        if indexing_status != "indexing":
            pass
    updated = (
        client.table("documents")
        .update(patch)
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to update indexing status",
            status_code=500,
        )
    return get_document(user, document_id)


def mark_document_not_current(
    user: AuthenticatedUser,
    document_id: UUID,
) -> DocumentOut:
    get_document(user, document_id)
    client = require_supabase_client()
    updated = (
        client.table("documents")
        .update(
            {
                "is_current": False,
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to mark document superseded",
            status_code=500,
        )
    return get_document(user, document_id)


def set_supersedes(
    user: AuthenticatedUser,
    document_id: UUID,
    *,
    supersedes_id: UUID,
) -> DocumentOut:
    get_document(user, document_id)
    get_document(user, supersedes_id)
    client = require_supabase_client()
    updated = (
        client.table("documents")
        .update(
            {
                "supersedes_id": str(supersedes_id),
                "is_current": True,
                "updated_at": now_iso(),
            },
        )
        .eq("id", str(document_id))
        .execute()
    )
    if not updated.data:
        raise AppError(
            "document_update_failed",
            "Failed to set supersedes link",
            status_code=500,
        )
    return get_document(user, document_id)


def count_processing_alerts(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> int:
    docs = list_documents(user, project_id=project_id)
    return sum(
        1
        for doc in docs
        if doc.processing_status
        in {ProcessingStatus.FAILED, ProcessingStatus.READY_PARTIAL}
    )


def recent_documents(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    limit: int = 5,
) -> list[dict[str, object]]:
    docs = list_documents(user, project_id=project_id)[:limit]
    return [
        {
            "id": str(doc.id),
            "project_id": str(doc.project_id),
            "filename": doc.original_filename,
            "status": doc.processing_status.value,
            "pending_candidates": doc.pending_candidates,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
        }
        for doc in docs
    ]


def delete_document(user: AuthenticatedUser, document_id: UUID) -> None:
    """
    Permanently remove an owned upload: storage object, chunks (cascade),
    extraction candidates (cascade), and the documents row.
    """
    document = get_document(user, document_id)
    client = require_supabase_client()

    # Best-effort storage cleanup — DB delete still proceeds if object is gone.
    try:
        client.storage.from_(STORAGE_BUCKET).remove([document.storage_path])
    except Exception:  # noqa: BLE001
        pass

    try:
        from app.services import chunk_repository

        chunk_repository.delete_chunks_for_document(document_id)
    except Exception:  # noqa: BLE001
        pass

    (
        client.table("documents")
        .delete()
        .eq("id", str(document_id))
        .eq("owner_id", str(user.id))
        .execute()
    )
    # PostgREST may return empty data even when delete succeeds — verify gone.
    remaining = (
        client.table("documents")
        .select("id")
        .eq("id", str(document_id))
        .eq("owner_id", str(user.id))
        .limit(1)
        .execute()
    )
    if remaining.data:
        raise AppError(
            "document_delete_failed",
            "Failed to delete document metadata",
            status_code=500,
        )
