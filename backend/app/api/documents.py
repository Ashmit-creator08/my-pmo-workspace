from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.core.errors import AppError
from app.core.security import AuthenticatedUser, get_current_user
from app.models.documents import (
    DocumentCategory,
    DocumentListResponse,
    DocumentOut,
    ManualUpdateCreate,
    ManualUpdateListResponse,
    ManualUpdateOut,
    SignedUrlResponse,
    UploadResult,
)
from app.pipelines.ingestion import retry_document
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DocumentListResponse)
def list_documents_endpoint(
    project_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentListResponse:
    items = document_service.list_documents(
        user,
        project_id=project_id,
        status=status,
        category=category,
    )
    return DocumentListResponse(items=items, total=len(items))


@router.post("/upload", response_model=UploadResult, status_code=201)
async def upload_documents_endpoint(
    project_id: UUID = Form(...),
    category: DocumentCategory = Form(...),
    description: str | None = Form(default=None),
    files: list[UploadFile] = File(...),
    user: AuthenticatedUser = Depends(get_current_user),
) -> UploadResult:
    if not files:
        raise AppError("no_files", "At least one file is required", status_code=400)
    payloads: list[tuple[str, str | None, bytes]] = []
    for upload in files:
        data = await upload.read()
        payloads.append(
            (
                upload.filename or "upload.bin",
                upload.content_type,
                data,
            ),
        )
    return document_service.upload_files(
        user,
        project_id=project_id,
        category=category,
        description=description,
        files=payloads,
    )


@router.post("/manual", response_model=ManualUpdateOut, status_code=201)
def create_manual_update_endpoint(
    payload: ManualUpdateCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ManualUpdateOut:
    manual, _document = document_service.create_manual_update(user, payload)
    return manual


@router.get("/manual", response_model=ManualUpdateListResponse)
def list_manual_updates_endpoint(
    project_id: UUID | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ManualUpdateListResponse:
    items = document_service.list_manual_updates(user, project_id=project_id)
    return ManualUpdateListResponse(items=items, total=len(items))


@router.get("/{document_id}", response_model=DocumentOut)
def get_document_endpoint(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentOut:
    return document_service.get_document(user, document_id)


@router.post("/{document_id}/retry", response_model=DocumentOut)
def retry_document_endpoint(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentOut:
    retry_document(user, document_id)
    return document_service.get_document(user, document_id)


@router.get("/{document_id}/download-url", response_model=SignedUrlResponse)
def download_url_endpoint(
    document_id: UUID,
    expires_in: int = Query(default=3600, ge=60, le=86_400),
    user: AuthenticatedUser = Depends(get_current_user),
) -> SignedUrlResponse:
    url = document_service.create_signed_url(
        user,
        document_id,
        expires_in=expires_in,
    )
    return SignedUrlResponse(
        document_id=document_id,
        url=url,
        expires_in=expires_in,
    )


@router.delete("/{document_id}", status_code=204)
def delete_document_endpoint(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> None:
    document_service.delete_document(user, document_id)
