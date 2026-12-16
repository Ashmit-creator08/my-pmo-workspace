from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.commercial import (
    REASON_NOT_RECORDED,
    InvoiceCreate,
    InvoiceOut,
    InvoiceStatus,
    InvoiceStatusHistoryOut,
    InvoiceUpdate,
    PurchaseOrderCreate,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
)
from app.models.project import ProjectOut, ProjectStatus
from app.services import (
    commercial_service,
    document_service,
    extraction_service,
    project_service,
)
from app.services.commercial_logic import compute_commercial_summary

client = TestClient(app)
TEST_SECRET = "phase5-test-jwt-secret"


@pytest.fixture(autouse=True)
def configure_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _auth(user_id: UUID | None = None) -> dict[str, str]:
    uid = user_id or uuid4()
    now = datetime.now(UTC)
    return {
        "Authorization": (
            "Bearer "
            + jwt.encode(
                {
                    "sub": str(uid),
                    "email": "owner@example.com",
                    "role": "authenticated",
                    "aud": "authenticated",
                    "iat": now,
                    "exp": now.timestamp() + 3600,
                },
                TEST_SECRET,
                algorithm="HS256",
            )
        )
    }


@pytest.fixture
def memory_store(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    projects: dict[str, ProjectOut] = {}
    pos: dict[str, PurchaseOrderOut] = {}
    invoices: dict[str, InvoiceOut] = {}
    history: dict[str, list[InvoiceStatusHistoryOut]] = {}

    def list_projects(
        user: AuthenticatedUser,
        *,
        query: str | None = None,
        status: str | None = None,
        health: str | None = None,
        include_archived: bool = False,
    ) -> list[ProjectOut]:
        items = [p for p in projects.values() if p.owner_id == user.id]
        if not include_archived:
            items = [p for p in items if p.archived_at is None]
        return items

    def assert_project_owned(
        user: AuthenticatedUser,
        project_id: UUID,
    ) -> ProjectOut:
        project = projects.get(str(project_id))
        if project is None or project.owner_id != user.id:
            raise AppError("project_not_found", "Project not found", status_code=404)
        return project

    def list_purchase_orders(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        query: str | None = None,
        status: str | None = None,
        currency: str | None = None,
    ) -> list[PurchaseOrderOut]:
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [po for po in pos.values() if po.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [po for po in items if po.project_id == project_id]
        if status:
            items = [po for po in items if po.status.value == status]
        if currency:
            items = [po for po in items if po.currency.upper() == currency.upper()]
        if query:
            needle = query.lower()
            items = [
                po
                for po in items
                if needle in po.po_number.lower()
                or needle in (po.client or "").lower()
            ]
        return items

    def get_purchase_order(user: AuthenticatedUser, po_id: UUID) -> PurchaseOrderOut:
        po = pos.get(str(po_id))
        if po is None:
            raise AppError("po_not_found", "Purchase order not found", status_code=404)
        assert_project_owned(user, po.project_id)
        return po

    def create_purchase_order(
        user: AuthenticatedUser,
        payload: PurchaseOrderCreate,
    ) -> PurchaseOrderOut:
        assert_project_owned(user, payload.project_id)
        for existing in pos.values():
            if (
                existing.project_id == payload.project_id
                and existing.po_number == payload.po_number
            ):
                raise AppError(
                    "duplicate_po_number",
                    "A purchase order with this number already exists for the project",
                    status_code=409,
                )
        item = PurchaseOrderOut(
            id=uuid4(),
            **payload.model_dump(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        pos[str(item.id)] = item
        return item

    def update_purchase_order(
        user: AuthenticatedUser,
        po_id: UUID,
        payload: PurchaseOrderUpdate,
    ) -> PurchaseOrderOut:
        current = get_purchase_order(user, po_id)
        data = current.model_dump()
        data.update(payload.model_dump(exclude_unset=True))
        updated = PurchaseOrderOut.model_validate(
            {**data, "updated_at": datetime.now(UTC)},
        )
        pos[str(po_id)] = updated
        return updated

    def delete_purchase_order(user: AuthenticatedUser, po_id: UUID) -> None:
        get_purchase_order(user, po_id)
        if any(inv.po_id == po_id for inv in invoices.values()):
            raise AppError(
                "po_delete_failed",
                "Failed to delete purchase order (it may still have invoices)",
                status_code=409,
            )
        del pos[str(po_id)]

    def _enrich(invoice: InvoiceOut) -> InvoiceOut:
        from app.services.commercial_logic import enrich_invoice

        return enrich_invoice(invoice)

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
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [inv for inv in invoices.values() if inv.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [inv for inv in items if inv.project_id == project_id]
        if po_id is not None:
            items = [inv for inv in items if inv.po_id == po_id]
        if status:
            items = [inv for inv in items if inv.status.value == status]
        if currency:
            items = [
                inv for inv in items if inv.currency.upper() == currency.upper()
            ]
        if query:
            needle = query.lower()
            items = [
                inv
                for inv in items
                if needle in inv.invoice_number.lower()
                or needle in (inv.pending_reason or "").lower()
            ]
        enriched = []
        for inv in items:
            copy = inv.model_copy(
                update={
                    "status_history": history.get(str(inv.id), [])
                    if include_history
                    else [],
                },
            )
            enriched.append(_enrich(copy))
        if pending_only:
            enriched = [inv for inv in enriched if inv.is_pending]
        if overdue_only:
            enriched = [inv for inv in enriched if inv.is_overdue]
        return enriched

    def get_invoice(
        user: AuthenticatedUser,
        invoice_id: UUID,
        *,
        include_history: bool = True,
    ) -> InvoiceOut:
        invoice = invoices.get(str(invoice_id))
        if invoice is None:
            raise AppError("invoice_not_found", "Invoice not found", status_code=404)
        assert_project_owned(user, invoice.project_id)
        return _enrich(
            invoice.model_copy(
                update={
                    "status_history": history.get(str(invoice_id), [])
                    if include_history
                    else [],
                },
            ),
        )

    def create_invoice(user: AuthenticatedUser, payload: InvoiceCreate) -> InvoiceOut:
        assert_project_owned(user, payload.project_id)
        po = get_purchase_order(user, payload.po_id)
        if po.project_id != payload.project_id:
            raise AppError(
                "po_project_mismatch",
                "Purchase order must belong to the same project as the invoice",
                status_code=422,
            )
        for existing in invoices.values():
            if (
                existing.project_id == payload.project_id
                and existing.invoice_number == payload.invoice_number
            ):
                raise AppError(
                    "duplicate_invoice_number",
                    "An invoice with this number already exists for the project",
                    status_code=409,
                )
        amount_paid = payload.amount_paid
        if payload.status in {InvoiceStatus.RAISED, InvoiceStatus.SUBMITTED}:
            amount_paid = Decimal("0")
        if payload.status == InvoiceStatus.PAID and amount_paid == 0:
            amount_paid = payload.amount
        item = InvoiceOut(
            id=uuid4(),
            **{**payload.model_dump(), "amount_paid": amount_paid},
            status_changed_at=datetime.now(UTC),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        invoices[str(item.id)] = item
        history[str(item.id)] = [
            InvoiceStatusHistoryOut(
                id=uuid4(),
                invoice_id=item.id,
                from_status=None,
                to_status=item.status.value,
                changed_at=datetime.now(UTC),
                note="Invoice created",
            ),
        ]
        return get_invoice(user, item.id)

    def update_invoice(
        user: AuthenticatedUser,
        invoice_id: UUID,
        payload: InvoiceUpdate,
    ) -> InvoiceOut:
        current = get_invoice(user, invoice_id, include_history=False)
        patch = payload.model_dump(exclude_unset=True)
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
            **patch,
        }
        validated = InvoiceCreate.model_validate(merged)
        amount_paid = validated.amount_paid
        if validated.status in {InvoiceStatus.RAISED, InvoiceStatus.SUBMITTED}:
            amount_paid = Decimal("0")
        if validated.status == InvoiceStatus.PAID and amount_paid == 0:
            amount_paid = validated.amount
        status_changed = validated.status != current.status
        updated = InvoiceOut(
            id=current.id,
            **{**validated.model_dump(), "amount_paid": amount_paid},
            status_changed_at=datetime.now(UTC)
            if status_changed
            else current.status_changed_at,
            created_at=current.created_at,
            updated_at=datetime.now(UTC),
        )
        invoices[str(invoice_id)] = updated
        if status_changed:
            history.setdefault(str(invoice_id), []).insert(
                0,
                InvoiceStatusHistoryOut(
                    id=uuid4(),
                    invoice_id=invoice_id,
                    from_status=current.status.value,
                    to_status=validated.status.value,
                    changed_at=datetime.now(UTC),
                    note="Status updated",
                ),
            )
        return get_invoice(user, invoice_id)

    def delete_invoice(user: AuthenticatedUser, invoice_id: UUID) -> None:
        get_invoice(user, invoice_id, include_history=False)
        del invoices[str(invoice_id)]
        history.pop(str(invoice_id), None)

    def get_commercial_summary(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
    ):
        return compute_commercial_summary(
            list_purchase_orders(user, project_id=project_id),
            list_invoices(user, project_id=project_id),
        )

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(
        commercial_service,
        "list_purchase_orders",
        list_purchase_orders,
    )
    monkeypatch.setattr(commercial_service, "get_purchase_order", get_purchase_order)
    monkeypatch.setattr(
        commercial_service,
        "create_purchase_order",
        create_purchase_order,
    )
    monkeypatch.setattr(
        commercial_service,
        "update_purchase_order",
        update_purchase_order,
    )
    monkeypatch.setattr(
        commercial_service,
        "delete_purchase_order",
        delete_purchase_order,
    )
    monkeypatch.setattr(commercial_service, "list_invoices", list_invoices)
    monkeypatch.setattr(commercial_service, "get_invoice", get_invoice)
    monkeypatch.setattr(commercial_service, "create_invoice", create_invoice)
    monkeypatch.setattr(commercial_service, "update_invoice", update_invoice)
    monkeypatch.setattr(commercial_service, "delete_invoice", delete_invoice)
    monkeypatch.setattr(
        commercial_service,
        "get_commercial_summary",
        get_commercial_summary,
    )
    monkeypatch.setattr(
        document_service,
        "recent_documents",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        document_service,
        "count_processing_alerts",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        extraction_service,
        "list_candidates",
        lambda *args, **kwargs: [],
    )

    return {
        "projects": projects,
        "pos": pos,
        "invoices": invoices,
        "history": history,
    }


def _seed_project(store: dict[str, object], owner_id: UUID) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=owner_id,
        name="Commercial Demo",
        client="Acme",
        status=ProjectStatus.ACTIVE,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project  # type: ignore[index]
    return project


def test_po_and_invoice_crud_and_duplicate_invoice(
    memory_store: dict[str, object],
) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    created_po = client.post(
        "/api/pos",
        headers=headers,
        json={
            "project_id": str(project.id),
            "po_number": "PO-100",
            "client": "Acme",
            "description": "Delivery",
            "value": "10000.00",
            "currency": "usd",
            "status": "issued",
            "issue_date": "2026-01-10",
        },
    )
    assert created_po.status_code == 201
    po = created_po.json()
    assert po["currency"] == "USD"

    listed = client.get("/api/pos", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    invoice = client.post(
        "/api/invoices",
        headers=headers,
        json={
            "project_id": str(project.id),
            "po_id": po["id"],
            "invoice_number": "INV-1",
            "amount": "2500",
            "currency": "USD",
            "status": "submitted",
            "due_date": (date.today() - timedelta(days=5)).isoformat(),
        },
    )
    assert invoice.status_code == 201
    body = invoice.json()
    assert body["status"] == "submitted"
    assert body["amount_paid"] in (0, "0", "0.00", 0.0)
    assert body["pending_reason_display"] == REASON_NOT_RECORDED
    assert body["is_pending"] is True
    assert body["is_overdue"] is True
    assert len(body["status_history"]) >= 1

    duplicate = client.post(
        "/api/invoices",
        headers=headers,
        json={
            "project_id": str(project.id),
            "po_id": po["id"],
            "invoice_number": "INV-1",
            "amount": "100",
            "currency": "USD",
            "status": "raised",
        },
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/invoices/{body['id']}",
        headers=headers,
        json={
            "status": "partially_paid",
            "amount_paid": "1000",
            "pending_reason": "Partial remittance",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "partially_paid"
    assert updated.json()["pending_reason_display"] == "Partial remittance"
    assert len(updated.json()["status_history"]) >= 2

    summary = client.get("/api/pos/summary", headers=headers)
    assert summary.status_code == 200
    payload = summary.json()
    assert payload["pending_invoices"] == 1
    assert payload["by_currency"][0]["currency"] == "USD"
    assert float(payload["by_currency"][0]["amount_paid"]) == 1000.0


def test_dashboard_commercial_metrics(
    memory_store: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import (
        dashboard_service,
        milestone_service,
        process_service,
        raid_service,
        task_service,
    )

    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    monkeypatch.setattr(task_service, "list_tasks", lambda *a, **k: [])
    monkeypatch.setattr(raid_service, "list_raid_items", lambda *a, **k: [])
    monkeypatch.setattr(milestone_service, "list_milestones", lambda *a, **k: [])
    monkeypatch.setattr(process_service, "list_process_records", lambda *a, **k: [])
    monkeypatch.setattr(dashboard_service, "task_service", task_service)
    monkeypatch.setattr(dashboard_service, "raid_service", raid_service)
    monkeypatch.setattr(dashboard_service, "milestone_service", milestone_service)
    monkeypatch.setattr(dashboard_service, "process_service", process_service)
    monkeypatch.setattr(dashboard_service, "commercial_service", commercial_service)
    monkeypatch.setattr(dashboard_service, "project_service", project_service)

    po = client.post(
        "/api/pos",
        headers=headers,
        json={
            "project_id": str(project.id),
            "po_number": "PO-EUR",
            "value": "5000",
            "currency": "EUR",
            "status": "issued",
        },
    ).json()
    client.post(
        "/api/invoices",
        headers=headers,
        json={
            "project_id": str(project.id),
            "po_id": po["id"],
            "invoice_number": "INV-EUR-1",
            "amount": "1200",
            "currency": "EUR",
            "status": "approved",
            "due_date": (date.today() - timedelta(days=2)).isoformat(),
        },
    )

    dashboard = client.get("/api/dashboard", headers=headers)
    assert dashboard.status_code == 200
    commercial = dashboard.json()["commercial"]
    assert commercial["available"] is True
    assert commercial["pending_items"] == 1
    assert commercial["overdue_items"] == 1
    assert commercial["by_currency"][0]["currency"] == "EUR"
