from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from app.models.commercial import (
    REASON_NOT_RECORDED,
    InvoiceOut,
    InvoiceStatus,
    POStatus,
    PurchaseOrderOut,
)
from app.services.commercial_logic import (
    compute_commercial_summary,
    display_pending_reason,
    enrich_invoice,
    paid_amount_for_invoice,
)


def _po(
    *,
    currency: str,
    value: str,
    status: POStatus = POStatus.ISSUED,
    po_id=None,
) -> PurchaseOrderOut:
    return PurchaseOrderOut(
        id=po_id or uuid4(),
        project_id=uuid4(),
        po_number=f"PO-{currency}",
        value=Decimal(value),
        currency=currency,
        status=status,
    )


def _invoice(
    *,
    po_id,
    currency: str,
    amount: str,
    status: InvoiceStatus,
    amount_paid: str = "0",
    due_date: date | None = None,
    pending_reason: str | None = None,
) -> InvoiceOut:
    return InvoiceOut(
        id=uuid4(),
        project_id=uuid4(),
        po_id=po_id,
        invoice_number=f"INV-{uuid4().hex[:6]}",
        amount=Decimal(amount),
        amount_paid=Decimal(amount_paid),
        currency=currency,
        status=status,
        due_date=due_date,
        pending_reason=pending_reason,
    )


def test_submitted_is_not_treated_as_paid() -> None:
    invoice = _invoice(
        po_id=uuid4(),
        currency="USD",
        amount="1000",
        status=InvoiceStatus.SUBMITTED,
        amount_paid="1000",
    )
    assert paid_amount_for_invoice(invoice) == Decimal("0")
    enriched = enrich_invoice(invoice)
    assert enriched.outstanding_amount == Decimal("1000")
    assert enriched.amount_paid == Decimal("0")


def test_reason_not_recorded_when_pending_reason_missing() -> None:
    assert display_pending_reason(None) == REASON_NOT_RECORDED
    assert display_pending_reason("   ") == REASON_NOT_RECORDED
    assert display_pending_reason("Waiting on finance") == "Waiting on finance"
    invoice = _invoice(
        po_id=uuid4(),
        currency="USD",
        amount="100",
        status=InvoiceStatus.APPROVED,
        pending_reason=None,
    )
    assert enrich_invoice(invoice).pending_reason_display == REASON_NOT_RECORDED


def test_multi_currency_totals_never_mixed() -> None:
    today = date(2026, 3, 16)
    usd_po = _po(currency="USD", value="10000")
    inr_po = _po(currency="INR", value="500000")
    invoices = [
        _invoice(
            po_id=usd_po.id,
            currency="USD",
            amount="4000",
            status=InvoiceStatus.PAID,
            amount_paid="4000",
        ),
        _invoice(
            po_id=usd_po.id,
            currency="USD",
            amount="2000",
            status=InvoiceStatus.SUBMITTED,
            due_date=today - timedelta(days=10),
        ),
        _invoice(
            po_id=inr_po.id,
            currency="INR",
            amount="100000",
            status=InvoiceStatus.PARTIALLY_PAID,
            amount_paid="25000",
            due_date=today - timedelta(days=45),
            pending_reason="Client query",
        ),
        _invoice(
            po_id=inr_po.id,
            currency="INR",
            amount="50000",
            status=InvoiceStatus.RAISED,
            due_date=today + timedelta(days=5),
        ),
    ]

    summary = compute_commercial_summary(
        [usd_po, inr_po],
        invoices,
        today=today,
    )
    by_currency = {row.currency: row for row in summary.by_currency}

    assert set(by_currency) == {"INR", "USD"}
    assert by_currency["USD"].po_value == Decimal("10000")
    assert by_currency["USD"].invoiced_amount == Decimal("6000")
    assert by_currency["USD"].amount_paid == Decimal("4000")
    assert by_currency["USD"].outstanding_amount == Decimal("2000")
    assert by_currency["USD"].po_balance == Decimal("4000")
    assert by_currency["USD"].utilisation_pct == 60.0

    assert by_currency["INR"].po_value == Decimal("500000")
    assert by_currency["INR"].invoiced_amount == Decimal("150000")
    assert by_currency["INR"].amount_paid == Decimal("25000")
    assert by_currency["INR"].outstanding_amount == Decimal("125000")
    assert by_currency["INR"].po_balance == Decimal("350000")

    # Never a single combined total across currencies.
    assert summary.pending_invoices == 3
    assert summary.overdue_invoices == 2
    ageing = {bucket.bucket: bucket for bucket in summary.ageing}
    assert ageing["0-30"].count == 1
    assert ageing["0-30"].outstanding_by_currency["USD"] == Decimal("2000")
    assert ageing["31-60"].count == 1
    assert ageing["31-60"].outstanding_by_currency["INR"] == Decimal("75000")


def test_cancelled_po_excluded_from_value() -> None:
    cancelled = _po(currency="EUR", value="9000", status=POStatus.CANCELLED)
    summary = compute_commercial_summary([cancelled], [])
    assert summary.by_currency[0].po_value == Decimal("0")


def test_partial_and_paid_status_distinctions() -> None:
    po_id = uuid4()
    invoices = [
        _invoice(
            po_id=po_id,
            currency="GBP",
            amount="100",
            status=InvoiceStatus.RAISED,
        ),
        _invoice(
            po_id=po_id,
            currency="GBP",
            amount="100",
            status=InvoiceStatus.APPROVED,
        ),
        _invoice(
            po_id=po_id,
            currency="GBP",
            amount="100",
            status=InvoiceStatus.PARTIALLY_PAID,
            amount_paid="40",
        ),
        _invoice(
            po_id=po_id,
            currency="GBP",
            amount="100",
            status=InvoiceStatus.PAID,
            amount_paid="0",
        ),
    ]
    summary = compute_commercial_summary(
        [_po(currency="GBP", value="1000", po_id=po_id)],
        invoices,
    )
    gbp = summary.by_currency[0]
    assert gbp.amount_paid == Decimal("140")
    assert gbp.outstanding_amount == Decimal("260")
