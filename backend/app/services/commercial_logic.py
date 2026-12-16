from datetime import date
from decimal import Decimal

from app.models.commercial import (
    PENDING_INVOICE_STATUSES,
    REASON_NOT_RECORDED,
    AgeingBucket,
    CommercialSummary,
    CurrencyTotals,
    InvoiceOut,
    InvoiceStatus,
    PurchaseOrderOut,
)


def display_pending_reason(reason: str | None) -> str:
    cleaned = (reason or "").strip()
    return cleaned if cleaned else REASON_NOT_RECORDED


def paid_amount_for_invoice(invoice: InvoiceOut) -> Decimal:
    if invoice.status == InvoiceStatus.PAID:
        return invoice.amount if invoice.amount_paid == 0 else invoice.amount_paid
    if invoice.status == InvoiceStatus.PARTIALLY_PAID:
        return invoice.amount_paid
    # raised / submitted / approved are not paid
    return Decimal("0")


def outstanding_for_invoice(invoice: InvoiceOut) -> Decimal:
    if invoice.status == InvoiceStatus.PAID:
        return Decimal("0")
    return max(invoice.amount - paid_amount_for_invoice(invoice), Decimal("0"))


def is_invoice_pending(invoice: InvoiceOut) -> bool:
    return invoice.status in PENDING_INVOICE_STATUSES


def is_invoice_overdue(invoice: InvoiceOut, *, today: date | None = None) -> bool:
    as_of = today or date.today()
    if not is_invoice_pending(invoice):
        return False
    if invoice.due_date is None:
        return False
    return invoice.due_date < as_of


def ageing_bucket_for(days_overdue: int) -> str:
    if days_overdue <= 30:
        return "0-30"
    if days_overdue <= 60:
        return "31-60"
    if days_overdue <= 90:
        return "61-90"
    return "90+"


def enrich_invoice(invoice: InvoiceOut, *, today: date | None = None) -> InvoiceOut:
    outstanding = outstanding_for_invoice(invoice)
    pending = is_invoice_pending(invoice)
    overdue = is_invoice_overdue(invoice, today=today)
    return invoice.model_copy(
        update={
            "pending_reason_display": display_pending_reason(invoice.pending_reason),
            "is_pending": pending,
            "is_overdue": overdue,
            "outstanding_amount": outstanding,
            "amount_paid": paid_amount_for_invoice(invoice),
        },
    )


def compute_commercial_summary(
    purchase_orders: list[PurchaseOrderOut],
    invoices: list[InvoiceOut],
    *,
    today: date | None = None,
) -> CommercialSummary:
    as_of = today or date.today()
    enriched = [enrich_invoice(invoice, today=as_of) for invoice in invoices]

    currencies = sorted(
        {
            *(po.currency.upper() for po in purchase_orders),
            *(invoice.currency.upper() for invoice in enriched),
        },
    )
    buckets: dict[str, CurrencyTotals] = {
        currency: CurrencyTotals(currency=currency) for currency in currencies
    }

    for po in purchase_orders:
        if po.status.value == "cancelled":
            continue
        bucket = buckets.setdefault(
            po.currency.upper(),
            CurrencyTotals(currency=po.currency.upper()),
        )
        bucket.po_value += Decimal(po.value)

    for invoice in enriched:
        currency = invoice.currency.upper()
        bucket = buckets.setdefault(currency, CurrencyTotals(currency=currency))
        bucket.invoiced_amount += Decimal(invoice.amount)
        paid = paid_amount_for_invoice(invoice)
        bucket.amount_paid += paid
        bucket.outstanding_amount += outstanding_for_invoice(invoice)

    for po in purchase_orders:
        if po.status.value == "cancelled":
            continue
        currency = po.currency.upper()
        bucket = buckets[currency]
        # Utilisation is reliable when invoice currency matches PO currency.
        matching_invoices = [
            inv
            for inv in enriched
            if inv.po_id == po.id and inv.currency.upper() == currency
        ]
        matching_invoiced = sum(
            (Decimal(inv.amount) for inv in matching_invoices),
            Decimal("0"),
        )
        bucket.po_balance += max(Decimal(po.value) - matching_invoiced, Decimal("0"))

    for bucket in buckets.values():
        if bucket.po_value > 0:
            # Utilisation uses invoiced against POs in this currency only.
            utilised = bucket.po_value - bucket.po_balance
            bucket.utilisation_pct = float(
                (utilised / bucket.po_value * Decimal("100")).quantize(
                    Decimal("0.01"),
                ),
            )
        else:
            bucket.utilisation_pct = None

    ageing_map = {
        "0-30": AgeingBucket(bucket="0-30"),
        "31-60": AgeingBucket(bucket="31-60"),
        "61-90": AgeingBucket(bucket="61-90"),
        "90+": AgeingBucket(bucket="90+"),
    }
    overdue = [invoice for invoice in enriched if invoice.is_overdue]
    for invoice in overdue:
        days = (as_of - invoice.due_date).days if invoice.due_date else 0
        key = ageing_bucket_for(days)
        ageing_map[key].count += 1
        currency = invoice.currency.upper()
        current = ageing_map[key].outstanding_by_currency.get(currency, Decimal("0"))
        ageing_map[key].outstanding_by_currency[currency] = (
            current + outstanding_for_invoice(invoice)
        )

    pending_items = [invoice for invoice in enriched if invoice.is_pending]
    return CommercialSummary(
        by_currency=list(buckets.values()),
        pending_invoices=len(pending_items),
        overdue_invoices=len(overdue),
        ageing=list(ageing_map.values()),
        pending_items=pending_items,
    )
