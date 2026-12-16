from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.commercial import (
    CommercialSummary,
    InvoiceCreate,
    InvoiceOut,
    InvoiceStatus,
    InvoiceStatusHistoryOut,
    InvoiceUpdate,
    PurchaseOrderCreate,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
)
from app.services import project_service
from app.services.commercial_logic import compute_commercial_summary, enrich_invoice
from app.services.serialization import now_iso, serialize_payload

PO_COLUMNS = (
    "id, project_id, po_number, client, description, value, currency, "
    "issue_date, valid_from, valid_to, status, notes, attachment_reference, "
    "created_at, updated_at"
)
INVOICE_COLUMNS = (
    "id, project_id, po_id, invoice_number, amount, amount_paid, currency, "
    "invoice_date, submission_date, due_date, payment_date, status, "
    "pending_reason, next_action, action_owner, expected_resolution_date, "
    "notes, attachment_reference, status_changed_at, created_at, updated_at"
)
HISTORY_COLUMNS = (
    "id, invoice_id, from_status, to_status, changed_at, note"
)


def _owned_project_ids(user: AuthenticatedUser) -> list[str]:
    projects = project_service.list_projects(user, include_archived=True)
    return [str(project.id) for project in projects]


def _to_po(row: dict[str, Any]) -> PurchaseOrderOut:
    return PurchaseOrderOut.model_validate(row)


def _to_invoice(
    row: dict[str, Any],
    history: list[InvoiceStatusHistoryOut] | None = None,
) -> InvoiceOut:
    invoice = InvoiceOut.model_validate(
        {
            **row,
            "pending_reason_display": "",
            "is_pending": False,
            "is_overdue": False,
            "outstanding_amount": 0,
            "status_history": history or [],
        },
    )
    return enrich_invoice(invoice)


def list_purchase_orders(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    query: str | None = None,
    status: str | None = None,
    currency: str | None = None,
) -> list[PurchaseOrderOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("purchase_orders")
            .select(PO_COLUMNS)
            .eq("project_id", str(project_id))
            .order("updated_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("purchase_orders")
            .select(PO_COLUMNS)
            .in_("project_id", project_ids)
            .order("updated_at", desc=True)
        )
    if status:
        builder = builder.eq("status", status)
    if currency:
        builder = builder.eq("currency", currency.upper())
    rows = builder.execute().data or []
    items = [_to_po(row) for row in rows]
    if query:
        needle = query.strip().lower()
        items = [
            item
            for item in items
            if needle in item.po_number.lower()
            or needle in (item.client or "").lower()
            or needle in (item.description or "").lower()
        ]
    return items


def get_purchase_order(user: AuthenticatedUser, po_id: UUID) -> PurchaseOrderOut:
    client = require_supabase_client()
    rows = (
        client.table("purchase_orders")
        .select(PO_COLUMNS)
        .eq("id", str(po_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("po_not_found", "Purchase order not found", status_code=404)
    po = _to_po(rows[0])
    project_service.assert_project_owned(user, po.project_id)
    return po


def create_purchase_order(
    user: AuthenticatedUser,
    payload: PurchaseOrderCreate,
) -> PurchaseOrderOut:
    project_service.assert_project_owned(user, payload.project_id)
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row.update({"created_at": now, "updated_at": now})
    try:
        created = client.table("purchase_orders").insert(row).execute()
    except Exception as exc:  # noqa: BLE001
        message = str(exc).lower()
        if (
            "purchase_orders_project_po_number_unique" in message
            or "duplicate" in message
        ):
            raise AppError(
                "duplicate_po_number",
                "A purchase order with this number already exists for the project",
                status_code=409,
            ) from exc
        raise
    if not created.data:
        raise AppError(
            "po_create_failed",
            "Failed to create purchase order",
            status_code=500,
        )
    return _to_po(created.data[0])


def update_purchase_order(
    user: AuthenticatedUser,
    po_id: UUID,
    payload: PurchaseOrderUpdate,
) -> PurchaseOrderOut:
    current = get_purchase_order(user, po_id)
    patch = serialize_payload(payload.model_dump(exclude_unset=True))
    if "project_id" in patch and patch["project_id"] is not None:
        project_service.assert_project_owned(user, UUID(str(patch["project_id"])))
    if not patch:
        return current
    patch["updated_at"] = now_iso()
    client = require_supabase_client()
    try:
        updated = (
            client.table("purchase_orders")
            .update(patch)
            .eq("id", str(po_id))
            .execute()
        )
    except Exception as exc:  # noqa: BLE001
        if "duplicate" in str(exc).lower():
            raise AppError(
                "duplicate_po_number",
                "A purchase order with this number already exists for the project",
                status_code=409,
            ) from exc
        raise
    if not updated.data:
        raise AppError(
            "po_update_failed",
            "Failed to update purchase order",
            status_code=500,
        )
    po = _to_po(updated.data[0])
    project_service.assert_project_owned(user, po.project_id)
    return po


def delete_purchase_order(user: AuthenticatedUser, po_id: UUID) -> None:
    get_purchase_order(user, po_id)
    client = require_supabase_client()
    try:
        client.table("purchase_orders").delete().eq("id", str(po_id)).execute()
    except Exception as exc:  # noqa: BLE001
        raise AppError(
            "po_delete_failed",
            "Failed to delete purchase order (it may still have invoices)",
            status_code=409,
            details={"error": str(exc)},
        ) from exc


def _load_history(invoice_id: UUID) -> list[InvoiceStatusHistoryOut]:
    client = require_supabase_client()
    rows = (
        client.table("invoice_status_history")
        .select(HISTORY_COLUMNS)
        .eq("invoice_id", str(invoice_id))
        .order("changed_at", desc=True)
        .execute()
        .data
        or []
    )
    return [InvoiceStatusHistoryOut.model_validate(row) for row in rows]


def _append_history(
    invoice_id: UUID,
    *,
    from_status: str | None,
    to_status: str,
    note: str | None = None,
) -> None:
    client = require_supabase_client()
    client.table("invoice_status_history").insert(
        {
            "invoice_id": str(invoice_id),
            "from_status": from_status,
            "to_status": to_status,
            "changed_at": now_iso(),
            "note": note,
        },
    ).execute()


def _normalize_payment_fields(data: dict[str, Any]) -> dict[str, Any]:
    status = data.get("status")
    amount = data.get("amount")
    amount_paid = data.get("amount_paid")
    if status == InvoiceStatus.PAID.value or status == InvoiceStatus.PAID:
        if amount_paid in (None, 0, "0", 0.0) and amount is not None:
            data["amount_paid"] = amount
    if status in {
        InvoiceStatus.RAISED.value,
        InvoiceStatus.SUBMITTED.value,
        InvoiceStatus.RAISED,
        InvoiceStatus.SUBMITTED,
    }:
        data["amount_paid"] = 0
    return data


def list_invoices(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    po_id: UUID | None = None,
    query: str | None = None,
    status: str | None = None,
    currency: str | None = None,
    pending_only: bool = False,
    overdue_only: bool = False,
    include_history: bool = False,
) -> list[InvoiceOut]:
    client = require_supabase_client()
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = (
            client.table("invoices")
            .select(INVOICE_COLUMNS)
            .eq("project_id", str(project_id))
            .order("updated_at", desc=True)
        )
    else:
        project_ids = _owned_project_ids(user)
        if not project_ids:
            return []
        builder = (
            client.table("invoices")
            .select(INVOICE_COLUMNS)
            .in_("project_id", project_ids)
            .order("updated_at", desc=True)
        )
    if po_id is not None:
        builder = builder.eq("po_id", str(po_id))
    if status:
        builder = builder.eq("status", status)
    if currency:
        builder = builder.eq("currency", currency.upper())
    rows = builder.execute().data or []
    items: list[InvoiceOut] = []
    for row in rows:
        history = _load_history(UUID(row["id"])) if include_history else []
        items.append(_to_invoice(row, history))
    if query:
        needle = query.strip().lower()
        items = [
            item
            for item in items
            if needle in item.invoice_number.lower()
            or needle in (item.pending_reason or "").lower()
            or needle in (item.action_owner or "").lower()
        ]
    if pending_only:
        items = [item for item in items if item.is_pending]
    if overdue_only:
        items = [item for item in items if item.is_overdue]
    return items


def get_invoice(
    user: AuthenticatedUser,
    invoice_id: UUID,
    *,
    include_history: bool = True,
) -> InvoiceOut:
    client = require_supabase_client()
    rows = (
        client.table("invoices")
        .select(INVOICE_COLUMNS)
        .eq("id", str(invoice_id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError("invoice_not_found", "Invoice not found", status_code=404)
    history = _load_history(invoice_id) if include_history else []
    invoice = _to_invoice(rows[0], history)
    project_service.assert_project_owned(user, invoice.project_id)
    return invoice


def create_invoice(user: AuthenticatedUser, payload: InvoiceCreate) -> InvoiceOut:
    project_service.assert_project_owned(user, payload.project_id)
    po = get_purchase_order(user, payload.po_id)
    if po.project_id != payload.project_id:
        raise AppError(
            "po_project_mismatch",
            "Purchase order must belong to the same project as the invoice",
            status_code=422,
        )
    client = require_supabase_client()
    now = now_iso()
    row = serialize_payload(payload.model_dump())
    row = _normalize_payment_fields(row)
    row.update(
        {
            "created_at": now,
            "updated_at": now,
            "status_changed_at": now,
        },
    )
    try:
        created = client.table("invoices").insert(row).execute()
    except Exception as exc:  # noqa: BLE001
        message = str(exc).lower()
        if (
            "invoices_project_invoice_number_unique" in message
            or "duplicate" in message
        ):
            raise AppError(
                "duplicate_invoice_number",
                "An invoice with this number already exists for the project",
                status_code=409,
            ) from exc
        raise
    if not created.data:
        raise AppError(
            "invoice_create_failed",
            "Failed to create invoice",
            status_code=500,
        )
    invoice_id = UUID(created.data[0]["id"])
    _append_history(
        invoice_id,
        from_status=None,
        to_status=str(created.data[0]["status"]),
        note="Invoice created",
    )
    return get_invoice(user, invoice_id)


def update_invoice(
    user: AuthenticatedUser,
    invoice_id: UUID,
    payload: InvoiceUpdate,
) -> InvoiceOut:
    current = get_invoice(user, invoice_id, include_history=False)
    patch_data = payload.model_dump(exclude_unset=True)
    if not patch_data:
        return current

    next_project_id = patch_data.get("project_id", current.project_id)
    next_po_id = patch_data.get("po_id", current.po_id)
    if "project_id" in patch_data and patch_data["project_id"] is not None:
        project_service.assert_project_owned(user, patch_data["project_id"])
    if "po_id" in patch_data or "project_id" in patch_data:
        po = get_purchase_order(user, next_po_id)
        if po.project_id != next_project_id:
            raise AppError(
                "po_project_mismatch",
                "Purchase order must belong to the same project as the invoice",
                status_code=422,
            )

    merged = {
        **current.model_dump(
            exclude={
                "id",
                "pending_reason_display",
                "is_pending",
                "is_overdue",
                "outstanding_amount",
                "status_changed_at",
                "created_at",
                "updated_at",
                "status_history",
            },
        ),
        **patch_data,
    }
    validated = InvoiceCreate.model_validate(merged)
    send_patch = serialize_payload(validated.model_dump())
    send_patch = _normalize_payment_fields(send_patch)
    send_patch["updated_at"] = now_iso()
    status_changed = validated.status != current.status
    if status_changed:
        send_patch["status_changed_at"] = now_iso()

    client = require_supabase_client()
    try:
        updated = (
            client.table("invoices")
            .update(send_patch)
            .eq("id", str(invoice_id))
            .execute()
        )
    except Exception as exc:  # noqa: BLE001
        if "duplicate" in str(exc).lower():
            raise AppError(
                "duplicate_invoice_number",
                "An invoice with this number already exists for the project",
                status_code=409,
            ) from exc
        raise
    if not updated.data:
        raise AppError(
            "invoice_update_failed",
            "Failed to update invoice",
            status_code=500,
        )
    if status_changed:
        _append_history(
            invoice_id,
            from_status=current.status.value,
            to_status=validated.status.value,
            note="Status updated",
        )
    return get_invoice(user, invoice_id)


def delete_invoice(user: AuthenticatedUser, invoice_id: UUID) -> None:
    get_invoice(user, invoice_id, include_history=False)
    client = require_supabase_client()
    client.table("invoices").delete().eq("id", str(invoice_id)).execute()


def get_commercial_summary(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> CommercialSummary:
    purchase_orders = list_purchase_orders(user, project_id=project_id)
    invoices = list_invoices(user, project_id=project_id, include_history=False)
    return compute_commercial_summary(purchase_orders, invoices)
