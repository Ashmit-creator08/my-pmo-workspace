from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

REASON_NOT_RECORDED = "Reason not recorded"


class POStatus(str, Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class InvoiceStatus(str, Enum):
    RAISED = "raised"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"


PENDING_INVOICE_STATUSES = {
    InvoiceStatus.RAISED,
    InvoiceStatus.SUBMITTED,
    InvoiceStatus.APPROVED,
    InvoiceStatus.PARTIALLY_PAID,
}


class PurchaseOrderBase(BaseModel):
    project_id: UUID
    po_number: str = Field(min_length=1, max_length=100)
    client: str | None = Field(default=None, max_length=200)
    description: str | None = None
    value: Decimal = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)
    issue_date: date | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    status: POStatus = POStatus.DRAFT
    notes: str | None = None
    attachment_reference: str | None = Field(default=None, max_length=500)

    @field_validator("po_number")
    @classmethod
    def po_number_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("PO number is required")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_upper(cls, value: str) -> str:
        return value.strip().upper()


class PurchaseOrderCreate(PurchaseOrderBase):
    pass


class PurchaseOrderUpdate(BaseModel):
    project_id: UUID | None = None
    po_number: str | None = Field(default=None, min_length=1, max_length=100)
    client: str | None = Field(default=None, max_length=200)
    description: str | None = None
    value: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    issue_date: date | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    status: POStatus | None = None
    notes: str | None = None
    attachment_reference: str | None = Field(default=None, max_length=500)

    @field_validator("po_number")
    @classmethod
    def po_number_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("PO number is required")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_upper(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.strip().upper()


class PurchaseOrderOut(PurchaseOrderBase):
    id: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PurchaseOrderListResponse(BaseModel):
    items: list[PurchaseOrderOut]
    total: int


class InvoiceBase(BaseModel):
    project_id: UUID
    po_id: UUID
    invoice_number: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(ge=0)
    amount_paid: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = Field(min_length=3, max_length=3)
    invoice_date: date | None = None
    submission_date: date | None = None
    due_date: date | None = None
    payment_date: date | None = None
    status: InvoiceStatus = InvoiceStatus.RAISED
    pending_reason: str | None = None
    next_action: str | None = None
    action_owner: str | None = Field(default=None, max_length=200)
    expected_resolution_date: date | None = None
    notes: str | None = None
    attachment_reference: str | None = Field(default=None, max_length=500)

    @field_validator("invoice_number")
    @classmethod
    def invoice_number_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Invoice number is required")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_upper(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_payment_fields(self) -> "InvoiceBase":
        if self.amount_paid > self.amount:
            raise ValueError("amount_paid cannot exceed amount")
        if self.status == InvoiceStatus.PAID and self.amount_paid == 0:
            self.amount_paid = self.amount
        if self.status == InvoiceStatus.PARTIALLY_PAID and self.amount_paid <= 0:
            raise ValueError("partially_paid invoices require amount_paid > 0")
        if self.status in {
            InvoiceStatus.RAISED,
            InvoiceStatus.SUBMITTED,
            InvoiceStatus.APPROVED,
        }:
            # Submitted/raised/approved are not paid.
            if self.amount_paid > 0 and self.status != InvoiceStatus.APPROVED:
                pass
            if self.status in {InvoiceStatus.RAISED, InvoiceStatus.SUBMITTED}:
                self.amount_paid = Decimal("0")
        return self


class InvoiceCreate(InvoiceBase):
    pass


class InvoiceUpdate(BaseModel):
    project_id: UUID | None = None
    po_id: UUID | None = None
    invoice_number: str | None = Field(default=None, min_length=1, max_length=100)
    amount: Decimal | None = Field(default=None, ge=0)
    amount_paid: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    invoice_date: date | None = None
    submission_date: date | None = None
    due_date: date | None = None
    payment_date: date | None = None
    status: InvoiceStatus | None = None
    pending_reason: str | None = None
    next_action: str | None = None
    action_owner: str | None = Field(default=None, max_length=200)
    expected_resolution_date: date | None = None
    notes: str | None = None
    attachment_reference: str | None = Field(default=None, max_length=500)

    @field_validator("invoice_number")
    @classmethod
    def invoice_number_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Invoice number is required")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_upper(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.strip().upper()


class InvoiceStatusHistoryOut(BaseModel):
    id: UUID
    invoice_id: UUID
    from_status: str | None = None
    to_status: str
    changed_at: datetime | None = None
    note: str | None = None


class InvoiceOut(InvoiceBase):
    id: UUID
    pending_reason_display: str = REASON_NOT_RECORDED
    is_pending: bool = False
    is_overdue: bool = False
    outstanding_amount: Decimal = Decimal("0")
    status_changed_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    status_history: list[InvoiceStatusHistoryOut] = Field(default_factory=list)


class InvoiceListResponse(BaseModel):
    items: list[InvoiceOut]
    total: int


class CurrencyTotals(BaseModel):
    currency: str
    po_value: Decimal = Decimal("0")
    invoiced_amount: Decimal = Decimal("0")
    amount_paid: Decimal = Decimal("0")
    outstanding_amount: Decimal = Decimal("0")
    po_balance: Decimal = Decimal("0")
    utilisation_pct: float | None = None


class AgeingBucket(BaseModel):
    bucket: str
    count: int = 0
    outstanding_by_currency: dict[str, Decimal] = Field(default_factory=dict)


class CommercialSummary(BaseModel):
    by_currency: list[CurrencyTotals]
    pending_invoices: int = 0
    overdue_invoices: int = 0
    ageing: list[AgeingBucket]
    pending_items: list[InvoiceOut] = Field(default_factory=list)
