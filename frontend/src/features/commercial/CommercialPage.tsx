import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import {
  INVOICE_STATUS_OPTIONS,
  PO_STATUS_OPTIONS,
  createInvoice,
  createPurchaseOrder,
  deleteInvoice,
  deletePurchaseOrder,
  formatMoney,
  getCommercialSummary,
  listInvoices,
  listPurchaseOrders,
  updateInvoice,
  updatePurchaseOrder,
  type CommercialSummary,
  type Invoice,
  type InvoiceInput,
  type InvoiceStatus,
  type POStatus,
  type PurchaseOrder,
  type PurchaseOrderInput,
} from "@/lib/commercial";
import { listProjects, type Project } from "@/lib/projects";
import { cn } from "@/lib/utils";

type Tab = "summary" | "pos" | "invoices";

function emptyPo(projectId = ""): PurchaseOrderInput {
  return {
    project_id: projectId,
    po_number: "",
    client: "",
    description: "",
    value: "0",
    currency: "USD",
    issue_date: null,
    valid_from: null,
    valid_to: null,
    status: "draft",
    notes: "",
    attachment_reference: "",
  };
}

function emptyInvoice(projectId = "", poId = ""): InvoiceInput {
  return {
    project_id: projectId,
    po_id: poId,
    invoice_number: "",
    amount: "0",
    amount_paid: "0",
    currency: "USD",
    invoice_date: null,
    submission_date: null,
    due_date: null,
    payment_date: null,
    status: "raised",
    pending_reason: "",
    next_action: "",
    action_owner: "",
    expected_resolution_date: null,
    notes: "",
    attachment_reference: "",
  };
}

export function CommercialPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [tab, setTab] = useState<Tab>("summary");
  const [projects, setProjects] = useState<Project[]>([]);
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [summary, setSummary] = useState<CommercialSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [pendingOnly, setPendingOnly] = useState(false);
  const [overdueOnly, setOverdueOnly] = useState(false);

  const [poForm, setPoForm] = useState<PurchaseOrderInput>(
    emptyPo(scopedProjectId || ""),
  );
  const [invoiceForm, setInvoiceForm] = useState<InvoiceInput>(
    emptyInvoice(scopedProjectId || ""),
  );
  const [editingPoId, setEditingPoId] = useState<string | null>(null);
  const [editingInvoiceId, setEditingInvoiceId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const projectPos = useMemo(() => {
    if (!invoiceForm.project_id) return pos;
    return pos.filter((item) => item.project_id === invoiceForm.project_id);
  }, [pos, invoiceForm.project_id]);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [poResult, invoiceResult, summaryResult, projectResult] =
        await Promise.all([
          listPurchaseOrders(session.access_token, {
            project_id: scopedProjectId,
            q: tab === "pos" ? q.trim() || undefined : undefined,
            status: tab === "pos" ? status || undefined : undefined,
          }),
          listInvoices(session.access_token, {
            project_id: scopedProjectId,
            q: tab === "invoices" ? q.trim() || undefined : undefined,
            status: tab === "invoices" ? status || undefined : undefined,
            pending: tab === "invoices" ? pendingOnly : undefined,
            overdue: tab === "invoices" ? overdueOnly : undefined,
            include_history: true,
          }),
          getCommercialSummary(session.access_token, {
            project_id: scopedProjectId,
          }),
          scopedProjectId
            ? Promise.resolve({ items: [] as Project[], total: 0 })
            : listProjects(session.access_token, { include_archived: true }),
        ]);
      setPos(poResult.items);
      setInvoices(invoiceResult.items);
      setSummary(summaryResult);
      if (!scopedProjectId) setProjects(projectResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load commercial data",
      );
    } finally {
      setLoading(false);
    }
  }, [
    session?.access_token,
    scopedProjectId,
    tab,
    q,
    status,
    pendingOnly,
    overdueOnly,
  ]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setEditingPoId(null);
    setEditingInvoiceId(null);
    setPoForm(emptyPo(scopedProjectId || ""));
    setInvoiceForm(emptyInvoice(scopedProjectId || ""));
  }, [scopedProjectId]);

  function projectName(id: string) {
    return (
      projects.find((project) => project.id === id)?.name || id.slice(0, 8)
    );
  }

  function poLabel(id: string) {
    const match = pos.find((item) => item.id === id);
    return match ? `${match.po_number} (${match.currency})` : id.slice(0, 8);
  }

  function resetPoForm() {
    setEditingPoId(null);
    setPoForm(emptyPo(scopedProjectId || ""));
  }

  function resetInvoiceForm() {
    setEditingInvoiceId(null);
    setInvoiceForm(emptyInvoice(scopedProjectId || ""));
  }

  function startEditPo(item: PurchaseOrder) {
    setEditingPoId(item.id);
    setPoForm({
      project_id: item.project_id,
      po_number: item.po_number,
      client: item.client,
      description: item.description,
      value: item.value,
      currency: item.currency,
      issue_date: item.issue_date,
      valid_from: item.valid_from,
      valid_to: item.valid_to,
      status: item.status,
      notes: item.notes,
      attachment_reference: item.attachment_reference,
    });
    setTab("pos");
  }

  function startEditInvoice(item: Invoice) {
    setEditingInvoiceId(item.id);
    setInvoiceForm({
      project_id: item.project_id,
      po_id: item.po_id,
      invoice_number: item.invoice_number,
      amount: item.amount,
      amount_paid: item.amount_paid,
      currency: item.currency,
      invoice_date: item.invoice_date,
      submission_date: item.submission_date,
      due_date: item.due_date,
      payment_date: item.payment_date,
      status: item.status,
      pending_reason: item.pending_reason,
      next_action: item.next_action,
      action_owner: item.action_owner,
      expected_resolution_date: item.expected_resolution_date,
      notes: item.notes,
      attachment_reference: item.attachment_reference,
    });
    setTab("invoices");
  }

  async function onSubmitPo(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: PurchaseOrderInput = {
      ...poForm,
      project_id: scopedProjectId || poForm.project_id,
      client: poForm.client || null,
      description: poForm.description || null,
      notes: poForm.notes || null,
      attachment_reference: poForm.attachment_reference || null,
      issue_date: poForm.issue_date || null,
      valid_from: poForm.valid_from || null,
      valid_to: poForm.valid_to || null,
      currency: poForm.currency.toUpperCase(),
      value: Number(poForm.value),
    };
    try {
      if (editingPoId) {
        await updatePurchaseOrder(session.access_token, editingPoId, payload);
      } else {
        await createPurchaseOrder(session.access_token, payload);
      }
      resetPoForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PO save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onSubmitInvoice(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: InvoiceInput = {
      ...invoiceForm,
      project_id: scopedProjectId || invoiceForm.project_id,
      amount: Number(invoiceForm.amount),
      amount_paid: Number(invoiceForm.amount_paid || 0),
      currency: invoiceForm.currency.toUpperCase(),
      pending_reason: invoiceForm.pending_reason || null,
      next_action: invoiceForm.next_action || null,
      action_owner: invoiceForm.action_owner || null,
      notes: invoiceForm.notes || null,
      attachment_reference: invoiceForm.attachment_reference || null,
      invoice_date: invoiceForm.invoice_date || null,
      submission_date: invoiceForm.submission_date || null,
      due_date: invoiceForm.due_date || null,
      payment_date: invoiceForm.payment_date || null,
      expected_resolution_date: invoiceForm.expected_resolution_date || null,
    };
    try {
      if (editingInvoiceId) {
        await updateInvoice(session.access_token, editingInvoiceId, payload);
      } else {
        await createInvoice(session.access_token, payload);
      }
      resetInvoiceForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invoice save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onDeletePo(poId: string) {
    if (!session?.access_token) return;
    try {
      await deletePurchaseOrder(session.access_token, poId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PO delete failed");
    }
  }

  async function onDeleteInvoice(invoiceId: string) {
    if (!session?.access_token) return;
    try {
      await deleteInvoice(session.access_token, invoiceId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invoice delete failed");
    }
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">
          PO & Invoices
        </h2>
        <p className="text-muted-foreground mt-1 text-sm">
          Track purchase orders and invoices by currency. Submitted is not paid.
          Totals never mix currencies.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["summary", "Commercial summary"],
            ["pos", "Purchase orders"],
            ["invoices", "Invoices"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            className={cn(
              "border-b-2 px-3 py-2 text-sm transition-colors",
              tab === value
                ? "border-primary text-primary font-medium"
                : "text-muted-foreground hover:text-foreground border-transparent",
            )}
            onClick={() => setTab(value)}
          >
            {label}
          </button>
        ))}
      </div>

      {error ? (
        <StatePanel tone="error" title="Commercial error" description={error} />
      ) : null}

      {loading ? <LoadingState label="Loading commercial data…" /> : null}

      {!loading && tab === "summary" ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatePanel
              title="Pending invoices"
              description={`${summary?.pending_invoices ?? 0} awaiting payment or progression`}
            />
            <StatePanel
              title="Overdue invoices"
              description={`${summary?.overdue_invoices ?? 0} past due date`}
            />
          </div>

          <div className="border-border overflow-hidden rounded-lg border">
            <div className="bg-muted/40 px-3 py-2.5">
              <h3 className="text-sm font-semibold tracking-tight">
                Totals by currency
              </h3>
            </div>
            <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-4 py-2 font-medium">Currency</th>
                  <th className="px-4 py-2 font-medium">PO value</th>
                  <th className="px-4 py-2 font-medium">Invoiced</th>
                  <th className="px-4 py-2 font-medium">Paid</th>
                  <th className="px-4 py-2 font-medium">Outstanding</th>
                  <th className="px-4 py-2 font-medium">PO balance</th>
                  <th className="px-4 py-2 font-medium">Utilisation</th>
                </tr>
              </thead>
              <tbody>
                {(summary?.by_currency ?? []).length === 0 ? (
                  <tr>
                    <td
                      colSpan={7}
                      className="text-muted-foreground px-4 py-6 text-center"
                    >
                      No commercial records yet.
                    </td>
                  </tr>
                ) : (
                  summary!.by_currency.map((row) => (
                    <tr key={row.currency} className="border-t">
                      <td className="px-4 py-2 font-medium">{row.currency}</td>
                      <td className="px-4 py-2">
                        {formatMoney(row.po_value, row.currency)}
                      </td>
                      <td className="px-4 py-2">
                        {formatMoney(row.invoiced_amount, row.currency)}
                      </td>
                      <td className="px-4 py-2">
                        {formatMoney(row.amount_paid, row.currency)}
                      </td>
                      <td className="px-4 py-2">
                        {formatMoney(row.outstanding_amount, row.currency)}
                      </td>
                      <td className="px-4 py-2">
                        {formatMoney(row.po_balance, row.currency)}
                      </td>
                      <td className="px-4 py-2">
                        {row.utilisation_pct == null
                          ? "—"
                          : `${row.utilisation_pct}%`}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
            </div>
          </div>

          <div className="border-border overflow-hidden rounded-lg border">
            <div className="bg-muted/40 px-3 py-2.5">
              <h3 className="text-sm font-semibold tracking-tight">
                Invoice ageing
              </h3>
            </div>
            <div className="overflow-x-auto">
            <table className="w-full min-w-[28rem] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-4 py-2 font-medium">Bucket</th>
                  <th className="px-4 py-2 font-medium">Count</th>
                  <th className="px-4 py-2 font-medium">Outstanding</th>
                </tr>
              </thead>
              <tbody>
                {(summary?.ageing ?? []).map((bucket) => (
                  <tr key={bucket.bucket} className="border-t">
                    <td className="px-4 py-2">{bucket.bucket} days</td>
                    <td className="px-4 py-2">{bucket.count}</td>
                    <td className="px-4 py-2">
                      {Object.keys(bucket.outstanding_by_currency).length === 0
                        ? "—"
                        : Object.entries(bucket.outstanding_by_currency)
                            .map(([currency, amount]) =>
                              formatMoney(amount, currency),
                            )
                            .join(" · ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </div>

          <div className="border-border overflow-hidden rounded-lg border">
            <div className="bg-muted/40 px-3 py-2.5">
              <h3 className="text-sm font-semibold tracking-tight">
                Pending invoices
              </h3>
            </div>
            <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-4 py-2 font-medium">Invoice</th>
                  <th className="px-4 py-2 font-medium">Status</th>
                  <th className="px-4 py-2 font-medium">Reason</th>
                  <th className="px-4 py-2 font-medium">Owner</th>
                  <th className="px-4 py-2 font-medium">Next action</th>
                  <th className="px-4 py-2 font-medium">Due</th>
                </tr>
              </thead>
              <tbody>
                {(summary?.pending_items ?? []).length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="text-muted-foreground px-4 py-6 text-center"
                    >
                      No pending invoices.
                    </td>
                  </tr>
                ) : (
                  summary!.pending_items.map((item) => (
                    <tr key={item.id} className="border-t">
                      <td className="px-4 py-2">
                        {item.invoice_number}
                        <div className="text-muted-foreground text-xs">
                          {formatMoney(item.outstanding_amount, item.currency)}
                          {item.is_overdue ? " · overdue" : ""}
                        </div>
                      </td>
                      <td className="px-4 py-2">{item.status}</td>
                      <td className="px-4 py-2">
                        {item.pending_reason_display}
                      </td>
                      <td className="px-4 py-2">
                        {item.action_owner || "—"}
                      </td>
                      <td className="px-4 py-2">{item.next_action || "—"}</td>
                      <td className="px-4 py-2">{item.due_date || "—"}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
            </div>
          </div>
        </div>
      ) : null}

      {!loading && tab === "pos" ? (
        <div className="space-y-4">
          <div className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-2">
            <Input
              placeholder="Search PO number, client, description…"
              value={q}
              onChange={(event) => setQ(event.target.value)}
            />
            <select
              className="border-input bg-background h-10 rounded-md border px-3 text-sm"
              value={status}
              onChange={(event) => setStatus(event.target.value)}
            >
              <option value="">All statuses</option>
              {PO_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <form
            onSubmit={onSubmitPo}
            className="border-border bg-card space-y-4 rounded-xl border p-4"
          >
            <div className="flex items-center justify-between gap-3">
              <h3 className="font-semibold tracking-tight">
                {editingPoId ? "Edit purchase order" : "New purchase order"}
              </h3>
              {editingPoId ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={resetPoForm}
                >
                  Cancel edit
                </Button>
              ) : null}
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {!scopedProjectId ? (
                <div className="space-y-2 md:col-span-2">
                  <Label htmlFor="po-project">Project</Label>
                  <select
                    id="po-project"
                    required
                    className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                    value={poForm.project_id}
                    onChange={(event) =>
                      setPoForm((current) => ({
                        ...current,
                        project_id: event.target.value,
                      }))
                    }
                  >
                    <option value="">Select project</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.name}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div className="space-y-2">
                <Label htmlFor="po-number">PO number</Label>
                <Input
                  id="po-number"
                  required
                  value={poForm.po_number}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      po_number: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-client">Client</Label>
                <Input
                  id="po-client"
                  value={poForm.client ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      client: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-value">Value</Label>
                <Input
                  id="po-value"
                  required
                  type="number"
                  min="0"
                  step="0.01"
                  value={poForm.value}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      value: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-currency">Currency</Label>
                <Input
                  id="po-currency"
                  required
                  maxLength={3}
                  value={poForm.currency}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      currency: event.target.value.toUpperCase(),
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-status">Status</Label>
                <select
                  id="po-status"
                  className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                  value={poForm.status}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      status: event.target.value as POStatus,
                    }))
                  }
                >
                  {PO_STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-issue">Issue date</Label>
                <Input
                  id="po-issue"
                  type="date"
                  value={poForm.issue_date ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      issue_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-from">Valid from</Label>
                <Input
                  id="po-from"
                  type="date"
                  value={poForm.valid_from ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      valid_from: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-to">Valid to</Label>
                <Input
                  id="po-to"
                  type="date"
                  value={poForm.valid_to ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      valid_to: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="po-desc">Description</Label>
                <Input
                  id="po-desc"
                  value={poForm.description ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      description: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-notes">Notes</Label>
                <Input
                  id="po-notes"
                  value={poForm.notes ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      notes: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="po-attach">Attachment reference</Label>
                <Input
                  id="po-attach"
                  value={poForm.attachment_reference ?? ""}
                  onChange={(event) =>
                    setPoForm((current) => ({
                      ...current,
                      attachment_reference: event.target.value,
                    }))
                  }
                />
              </div>
            </div>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : editingPoId ? "Update PO" : "Create PO"}
            </Button>
          </form>

          <div className="border-border overflow-hidden rounded-lg border">
            <div className="overflow-x-auto">
            <table className="w-full min-w-[36rem] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-4 py-2 font-medium">PO</th>
                  {!scopedProjectId ? (
                    <th className="px-4 py-2 font-medium">Project</th>
                  ) : null}
                  <th className="px-4 py-2 font-medium">Value</th>
                  <th className="px-4 py-2 font-medium">Status</th>
                  <th className="px-4 py-2 font-medium">Client</th>
                  <th className="px-4 py-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {pos.length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="text-muted-foreground px-4 py-6 text-center"
                    >
                      No purchase orders yet.
                    </td>
                  </tr>
                ) : (
                  pos.map((item) => (
                    <tr key={item.id} className="border-t">
                      <td className="px-4 py-2 font-medium">{item.po_number}</td>
                      {!scopedProjectId ? (
                        <td className="px-4 py-2">
                          {projectName(item.project_id)}
                        </td>
                      ) : null}
                      <td className="px-4 py-2">
                        {formatMoney(item.value, item.currency)}
                      </td>
                      <td className="px-4 py-2">{item.status}</td>
                      <td className="px-4 py-2">{item.client || "—"}</td>
                      <td className="px-4 py-2">
                        <div className="flex gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => startEditPo(item)}
                          >
                            Edit
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => void onDeletePo(item.id)}
                          >
                            Delete
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
            </div>
          </div>
        </div>
      ) : null}

      {!loading && tab === "invoices" ? (
        <div className="space-y-4">
          <div className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-4">
            <Input
              placeholder="Search invoice, reason, owner…"
              value={q}
              onChange={(event) => setQ(event.target.value)}
            />
            <select
              className="border-input bg-background h-10 rounded-md border px-3 text-sm"
              value={status}
              onChange={(event) => setStatus(event.target.value)}
            >
              <option value="">All statuses</option>
              {INVOICE_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={pendingOnly}
                onChange={(event) => setPendingOnly(event.target.checked)}
              />
              Pending only
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(event) => setOverdueOnly(event.target.checked)}
              />
              Overdue only
            </label>
          </div>

          <form
            onSubmit={onSubmitInvoice}
            className="border-border bg-card space-y-4 rounded-xl border p-4"
          >
            <div className="flex items-center justify-between gap-3">
              <h3 className="font-semibold tracking-tight">
                {editingInvoiceId ? "Edit invoice" : "New invoice"}
              </h3>
              {editingInvoiceId ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={resetInvoiceForm}
                >
                  Cancel edit
                </Button>
              ) : null}
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {!scopedProjectId ? (
                <div className="space-y-2 md:col-span-2">
                  <Label htmlFor="inv-project">Project</Label>
                  <select
                    id="inv-project"
                    required
                    className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                    value={invoiceForm.project_id}
                    onChange={(event) =>
                      setInvoiceForm((current) => ({
                        ...current,
                        project_id: event.target.value,
                        po_id: "",
                      }))
                    }
                  >
                    <option value="">Select project</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.name}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div className="space-y-2">
                <Label htmlFor="inv-po">Associated PO</Label>
                <select
                  id="inv-po"
                  required
                  className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                  value={invoiceForm.po_id}
                  onChange={(event) => {
                    const selected = pos.find(
                      (item) => item.id === event.target.value,
                    );
                    setInvoiceForm((current) => ({
                      ...current,
                      po_id: event.target.value,
                      currency: selected?.currency || current.currency,
                    }));
                  }}
                >
                  <option value="">Select PO</option>
                  {projectPos.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.po_number} ({item.currency})
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-number">Invoice number</Label>
                <Input
                  id="inv-number"
                  required
                  value={invoiceForm.invoice_number}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      invoice_number: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-amount">Amount</Label>
                <Input
                  id="inv-amount"
                  required
                  type="number"
                  min="0"
                  step="0.01"
                  value={invoiceForm.amount}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      amount: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-paid">Amount paid</Label>
                <Input
                  id="inv-paid"
                  type="number"
                  min="0"
                  step="0.01"
                  value={invoiceForm.amount_paid ?? "0"}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      amount_paid: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-currency">Currency</Label>
                <Input
                  id="inv-currency"
                  required
                  maxLength={3}
                  value={invoiceForm.currency}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      currency: event.target.value.toUpperCase(),
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-status">Status</Label>
                <select
                  id="inv-status"
                  className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                  value={invoiceForm.status}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      status: event.target.value as InvoiceStatus,
                    }))
                  }
                >
                  {INVOICE_STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-date">Invoice date</Label>
                <Input
                  id="inv-date"
                  type="date"
                  value={invoiceForm.invoice_date ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      invoice_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-submit">Submission date</Label>
                <Input
                  id="inv-submit"
                  type="date"
                  value={invoiceForm.submission_date ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      submission_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-due">Due date</Label>
                <Input
                  id="inv-due"
                  type="date"
                  value={invoiceForm.due_date ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      due_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-pay">Payment date</Label>
                <Input
                  id="inv-pay"
                  type="date"
                  value={invoiceForm.payment_date ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      payment_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="inv-reason">Pending reason</Label>
                <Input
                  id="inv-reason"
                  placeholder="Shown as Reason not recorded when empty"
                  value={invoiceForm.pending_reason ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      pending_reason: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-next">Next action</Label>
                <Input
                  id="inv-next"
                  value={invoiceForm.next_action ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      next_action: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-owner">Action owner</Label>
                <Input
                  id="inv-owner"
                  value={invoiceForm.action_owner ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      action_owner: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-resolve">Expected resolution</Label>
                <Input
                  id="inv-resolve"
                  type="date"
                  value={invoiceForm.expected_resolution_date ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      expected_resolution_date: event.target.value || null,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="inv-attach">Attachment reference</Label>
                <Input
                  id="inv-attach"
                  value={invoiceForm.attachment_reference ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      attachment_reference: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="inv-notes">Notes</Label>
                <Input
                  id="inv-notes"
                  value={invoiceForm.notes ?? ""}
                  onChange={(event) =>
                    setInvoiceForm((current) => ({
                      ...current,
                      notes: event.target.value,
                    }))
                  }
                />
              </div>
            </div>
            <Button type="submit" disabled={saving}>
              {saving
                ? "Saving…"
                : editingInvoiceId
                  ? "Update invoice"
                  : "Create invoice"}
            </Button>
          </form>

          <div className="border-border overflow-hidden rounded-lg border">
            <div className="overflow-x-auto">
            <table className="w-full min-w-[36rem] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-4 py-2 font-medium">Invoice</th>
                  <th className="px-4 py-2 font-medium">PO</th>
                  <th className="px-4 py-2 font-medium">Amount</th>
                  <th className="px-4 py-2 font-medium">Status</th>
                  <th className="px-4 py-2 font-medium">Reason</th>
                  <th className="px-4 py-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {invoices.length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="text-muted-foreground px-4 py-6 text-center"
                    >
                      No invoices yet.
                    </td>
                  </tr>
                ) : (
                  invoices.map((item) => (
                    <tr key={item.id} className="border-t align-top">
                      <td className="px-4 py-2">
                        <div className="font-medium">{item.invoice_number}</div>
                        <div className="text-muted-foreground text-xs">
                          {item.is_overdue ? "Overdue · " : ""}
                          due {item.due_date || "—"}
                        </div>
                        {item.status_history?.length ? (
                          <div className="text-muted-foreground mt-1 text-xs">
                            History:{" "}
                            {item.status_history
                              .slice(0, 3)
                              .map(
                                (entry) =>
                                  `${entry.from_status ?? "new"}→${entry.to_status}`,
                              )
                              .join(", ")}
                          </div>
                        ) : null}
                      </td>
                      <td className="px-4 py-2">{poLabel(item.po_id)}</td>
                      <td className="px-4 py-2">
                        {formatMoney(item.amount, item.currency)}
                        <div className="text-muted-foreground text-xs">
                          outstanding{" "}
                          {formatMoney(item.outstanding_amount, item.currency)}
                        </div>
                      </td>
                      <td className="px-4 py-2">{item.status}</td>
                      <td className="px-4 py-2">
                        {item.pending_reason_display}
                        <div className="text-muted-foreground text-xs">
                          {item.action_owner || "No owner"}
                          {item.next_action ? ` · ${item.next_action}` : ""}
                        </div>
                      </td>
                      <td className="px-4 py-2">
                        <div className="flex gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => startEditInvoice(item)}
                          >
                            Edit
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => void onDeleteInvoice(item.id)}
                          >
                            Delete
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
