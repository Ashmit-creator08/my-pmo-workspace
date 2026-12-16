from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.commercial import (
    InvoiceCreate,
    InvoiceListResponse,
    InvoiceOut,
    InvoiceUpdate,
)
from app.services import commercial_service

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("", response_model=InvoiceListResponse)
def list_invoices_endpoint(
    project_id: UUID | None = Query(default=None),
    po_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    currency: str | None = Query(default=None),
    pending: bool = Query(default=False),
    overdue: bool = Query(default=False),
    include_history: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> InvoiceListResponse:
    items = commercial_service.list_invoices(
        user,
        project_id=project_id,
        po_id=po_id,
        query=q,
        status=status,
        currency=currency,
        pending_only=pending,
        overdue_only=overdue,
        include_history=include_history,
    )
    return InvoiceListResponse(items=items, total=len(items))


@router.post("", response_model=InvoiceOut, status_code=201)
def create_invoice_endpoint(
    payload: InvoiceCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> InvoiceOut:
    return commercial_service.create_invoice(user, payload)


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice_endpoint(
    invoice_id: UUID,
    include_history: bool = Query(default=True),
    user: AuthenticatedUser = Depends(get_current_user),
) -> InvoiceOut:
    return commercial_service.get_invoice(
        user,
        invoice_id,
        include_history=include_history,
    )


@router.patch("/{invoice_id}", response_model=InvoiceOut)
def update_invoice_endpoint(
    invoice_id: UUID,
    payload: InvoiceUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> InvoiceOut:
    return commercial_service.update_invoice(user, invoice_id, payload)


@router.delete("/{invoice_id}", status_code=204)
def delete_invoice_endpoint(
    invoice_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    commercial_service.delete_invoice(user, invoice_id)
    return Response(status_code=204)
