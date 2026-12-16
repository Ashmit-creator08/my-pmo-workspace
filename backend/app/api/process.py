from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.process import (
    ProcessRecordCreate,
    ProcessRecordListResponse,
    ProcessRecordOut,
    ProcessRecordUpdate,
)
from app.services import process_service

router = APIRouter(prefix="/process", tags=["process"])


@router.get("", response_model=ProcessRecordListResponse)
def list_process_endpoint(
    project_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    record_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProcessRecordListResponse:
    items = process_service.list_process_records(
        user,
        project_id=project_id,
        query=q,
        record_type=record_type,
        status=status,
        priority=priority,
    )
    return ProcessRecordListResponse(items=items, total=len(items))


@router.post("", response_model=ProcessRecordOut, status_code=201)
def create_process_endpoint(
    payload: ProcessRecordCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProcessRecordOut:
    return process_service.create_process_record(user, payload)


@router.get("/{record_id}", response_model=ProcessRecordOut)
def get_process_endpoint(
    record_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProcessRecordOut:
    return process_service.get_process_record(user, record_id)


@router.patch("/{record_id}", response_model=ProcessRecordOut)
def update_process_endpoint(
    record_id: UUID,
    payload: ProcessRecordUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ProcessRecordOut:
    return process_service.update_process_record(user, record_id, payload)


@router.delete("/{record_id}", status_code=204)
def delete_process_endpoint(
    record_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    process_service.delete_process_record(user, record_id)
    return Response(status_code=204)
