from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import AuthenticatedUser, get_current_user
from app.models.commercial import (
    CommercialSummary,
    PurchaseOrderCreate,
    PurchaseOrderListResponse,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
)
from app.services import commercial_service

router = APIRouter(prefix="/pos", tags=["purchase-orders"])


@router.get("/summary", response_model=CommercialSummary)
def commercial_summary_endpoint(
    project_id: UUID | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> CommercialSummary:
    return commercial_service.get_commercial_summary(user, project_id=project_id)


@router.get("", response_model=PurchaseOrderListResponse)
def list_pos_endpoint(
    project_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    currency: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> PurchaseOrderListResponse:
    items = commercial_service.list_purchase_orders(
        user,
        project_id=project_id,
        query=q,
        status=status,
        currency=currency,
    )
    return PurchaseOrderListResponse(items=items, total=len(items))


@router.post("", response_model=PurchaseOrderOut, status_code=201)
def create_po_endpoint(
    payload: PurchaseOrderCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> PurchaseOrderOut:
    return commercial_service.create_purchase_order(user, payload)


@router.get("/{po_id}", response_model=PurchaseOrderOut)
def get_po_endpoint(
    po_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> PurchaseOrderOut:
    return commercial_service.get_purchase_order(user, po_id)


@router.patch("/{po_id}", response_model=PurchaseOrderOut)
def update_po_endpoint(
    po_id: UUID,
    payload: PurchaseOrderUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> PurchaseOrderOut:
    return commercial_service.update_purchase_order(user, po_id, payload)


@router.delete("/{po_id}", status_code=204)
def delete_po_endpoint(
    po_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    commercial_service.delete_purchase_order(user, po_id)
    return Response(status_code=204)
