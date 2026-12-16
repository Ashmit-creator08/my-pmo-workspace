import { apiFetch } from "@/lib/api";

export type POStatus = "draft" | "issued" | "closed" | "cancelled";
export type InvoiceStatus =
  | "raised"
  | "submitted"
  | "approved"
  | "partially_paid"
  | "paid";

export type PurchaseOrder = {
  id: string;
  project_id: string;
  po_number: string;
  client: string | null;
  description: string | null;
  value: string | number;
  currency: string;
  issue_date: string | null;
  valid_from: string | null;
  valid_to: string | null;
  status: POStatus;
  notes: string | null;
  attachment_reference: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type InvoiceStatusHistory = {
  id: string;
  invoice_id: string;
  from_status: string | null;
  to_status: string;
  changed_at: string | null;
  note: string | null;
};

export type Invoice = {
  id: string;
  project_id: string;
  po_id: string;
  invoice_number: string;
  amount: string | number;
  amount_paid: string | number;
  currency: string;
  invoice_date: string | null;
  submission_date: string | null;
  due_date: string | null;
  payment_date: string | null;
  status: InvoiceStatus;
  pending_reason: string | null;
  pending_reason_display: string;
  next_action: string | null;
  action_owner: string | null;
  expected_resolution_date: string | null;
  notes: string | null;
  attachment_reference: string | null;
  is_pending: boolean;
  is_overdue: boolean;
  outstanding_amount: string | number;
  status_changed_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  status_history: InvoiceStatusHistory[];
};

export type CurrencyTotals = {
  currency: string;
  po_value: string | number;
  invoiced_amount: string | number;
  amount_paid: string | number;
  outstanding_amount: string | number;
  po_balance: string | number;
  utilisation_pct: number | null;
};

export type AgeingBucket = {
  bucket: string;
  count: number;
  outstanding_by_currency: Record<string, string | number>;
};

export type CommercialSummary = {
  by_currency: CurrencyTotals[];
  pending_invoices: number;
  overdue_invoices: number;
  ageing: AgeingBucket[];
  pending_items: Invoice[];
};

export type PurchaseOrderInput = {
  project_id: string;
  po_number: string;
  client?: string | null;
  description?: string | null;
  value: string | number;
  currency: string;
  issue_date?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
  status?: POStatus;
  notes?: string | null;
  attachment_reference?: string | null;
};

export type InvoiceInput = {
  project_id: string;
  po_id: string;
  invoice_number: string;
  amount: string | number;
  amount_paid?: string | number;
  currency: string;
  invoice_date?: string | null;
  submission_date?: string | null;
  due_date?: string | null;
  payment_date?: string | null;
  status?: InvoiceStatus;
  pending_reason?: string | null;
  next_action?: string | null;
  action_owner?: string | null;
  expected_resolution_date?: string | null;
  notes?: string | null;
  attachment_reference?: string | null;
};

export const PO_STATUS_OPTIONS = [
  { value: "draft", label: "Draft" },
  { value: "issued", label: "Issued" },
  { value: "closed", label: "Closed" },
  { value: "cancelled", label: "Cancelled" },
] as const;

export const INVOICE_STATUS_OPTIONS = [
  { value: "raised", label: "Raised" },
  { value: "submitted", label: "Submitted" },
  { value: "approved", label: "Approved" },
  { value: "partially_paid", label: "Partially paid" },
  { value: "paid", label: "Paid" },
] as const;

function toQuery(params: Record<string, string | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (!value) continue;
    search.set(key, value);
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function formatMoney(
  amount: string | number | null | undefined,
  currency?: string,
) {
  const value = Number(amount ?? 0);
  const formatted = Number.isFinite(value)
    ? value.toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    : String(amount ?? "0");
  return currency ? `${currency} ${formatted}` : formatted;
}

export function listPurchaseOrders(
  token: string,
  params: {
    project_id?: string;
    q?: string;
    status?: string;
    currency?: string;
  } = {},
) {
  return apiFetch<{ items: PurchaseOrder[]; total: number }>(
    `/api/pos${toQuery(params)}`,
    { token },
  );
}

export function createPurchaseOrder(token: string, payload: PurchaseOrderInput) {
  return apiFetch<PurchaseOrder>("/api/pos", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updatePurchaseOrder(
  token: string,
  poId: string,
  payload: Partial<PurchaseOrderInput>,
) {
  return apiFetch<PurchaseOrder>(`/api/pos/${poId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deletePurchaseOrder(token: string, poId: string) {
  return apiFetch<void>(`/api/pos/${poId}`, {
    method: "DELETE",
    token,
  });
}

export function listInvoices(
  token: string,
  params: {
    project_id?: string;
    po_id?: string;
    q?: string;
    status?: string;
    currency?: string;
    pending?: boolean;
    overdue?: boolean;
    include_history?: boolean;
  } = {},
) {
  return apiFetch<{ items: Invoice[]; total: number }>(
    `/api/invoices${toQuery({
      project_id: params.project_id,
      po_id: params.po_id,
      q: params.q,
      status: params.status,
      currency: params.currency,
      pending: params.pending ? "true" : undefined,
      overdue: params.overdue ? "true" : undefined,
      include_history: params.include_history ? "true" : undefined,
    })}`,
    { token },
  );
}

export function createInvoice(token: string, payload: InvoiceInput) {
  return apiFetch<Invoice>("/api/invoices", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateInvoice(
  token: string,
  invoiceId: string,
  payload: Partial<InvoiceInput>,
) {
  return apiFetch<Invoice>(`/api/invoices/${invoiceId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deleteInvoice(token: string, invoiceId: string) {
  return apiFetch<void>(`/api/invoices/${invoiceId}`, {
    method: "DELETE",
    token,
  });
}

export function getCommercialSummary(
  token: string,
  params: { project_id?: string } = {},
) {
  return apiFetch<CommercialSummary>(
    `/api/pos/summary${toQuery(params)}`,
    { token },
  );
}
