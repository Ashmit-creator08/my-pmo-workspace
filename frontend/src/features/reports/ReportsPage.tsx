import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import { listProjects, type Project } from "@/lib/projects";
import {
  generateReport,
  getReport,
  getReportDownloadUrl,
  listReports,
  updateReportCommentary,
  type ProjectReport,
  type ReportType,
} from "@/lib/reports";

function defaultPeriod(type: ReportType): { start: string; end: string } {
  const end = new Date();
  const start = new Date(end);
  if (type === "monthly") {
    start.setDate(1);
  } else {
    start.setDate(end.getDate() - 6);
  }
  const iso = (d: Date) => d.toISOString().slice(0, 10);
  return { start: iso(start), end: iso(end) };
}

export function ReportsPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [projects, setProjects] = useState<Project[]>([]);
  const [reports, setReports] = useState<ProjectReport[]>([]);
  const [selected, setSelected] = useState<ProjectReport | null>(null);
  const [reportType, setReportType] = useState<ReportType>("weekly");
  const [projectId, setProjectId] = useState(scopedProjectId || "");
  const defaults = useMemo(() => defaultPeriod(reportType), [reportType]);
  const [periodStart, setPeriodStart] = useState(defaults.start);
  const [periodEnd, setPeriodEnd] = useState(defaults.end);
  const [commentary, setCommentary] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const next = defaultPeriod(reportType);
    setPeriodStart(next.start);
    setPeriodEnd(next.end);
  }, [reportType]);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const scope = scopedProjectId || undefined;
      const [history, projectResult] = await Promise.all([
        listReports(session.access_token, { project_id: scope }),
        scopedProjectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: false }),
      ]);
      setReports(history.items);
      if (!scopedProjectId) setProjects(projectResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load reports",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, scopedProjectId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (scopedProjectId) setProjectId(scopedProjectId);
  }, [scopedProjectId]);

  async function onGenerate(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    if (reportType !== "consolidated" && !projectId) {
      setError("Select a project for weekly/monthly reports");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const report = await generateReport(session.access_token, {
        report_type: reportType,
        project_id: reportType === "consolidated" ? null : projectId,
        period_start: periodStart,
        period_end: periodEnd,
      });
      setSelected(report);
      setCommentary(report.commentary_final || report.commentary_draft || "");
      setNotice("Report generated from live database snapshot.");
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Generate failed",
      );
    } finally {
      setBusy(false);
    }
  }

  async function openReport(id: string) {
    if (!session?.access_token) return;
    setBusy(true);
    setError(null);
    try {
      const report = await getReport(session.access_token, id);
      setSelected(report);
      setCommentary(report.commentary_final || report.commentary_draft || "");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to open report",
      );
    } finally {
      setBusy(false);
    }
  }

  async function onSaveCommentary() {
    if (!session?.access_token || !selected) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await updateReportCommentary(
        session.access_token,
        selected.id,
        { commentary_final: commentary, status: "final" },
      );
      setSelected(updated);
      setNotice("Commentary saved and PDF regenerated.");
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Save failed",
      );
    } finally {
      setBusy(false);
    }
  }

  async function onDownload() {
    if (!session?.access_token || !selected) return;
    setBusy(true);
    setError(null);
    try {
      const result = await getReportDownloadUrl(
        session.access_token,
        selected.id,
      );
      window.open(result.url, "_blank", "noopener,noreferrer");
    } catch (err) {
      // Fallback: authenticated PDF endpoint
      try {
        const base =
          import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ||
          "http://localhost:8000";
        const response = await fetch(
          `${base}/api/reports/${selected.id}/pdf`,
          {
            headers: { Authorization: `Bearer ${session.access_token}` },
          },
        );
        if (!response.ok) throw new Error("PDF download failed");
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `${selected.title || "report"}.pdf`;
        anchor.click();
        URL.revokeObjectURL(url);
      } catch (inner) {
        setError(
          err instanceof ApiError
            ? err.message
            : inner instanceof Error
              ? inner.message
              : "Download failed",
        );
      }
    } finally {
      setBusy(false);
    }
  }

  const snapshot = selected?.fact_snapshot as
    | {
        health?: { projects?: Array<Record<string, string>> };
        tasks?: { open_count?: number; overdue_count?: number };
        raid?: { critical_count?: number };
        commercial?: {
          purchase_orders?: unknown[];
          invoices?: unknown[];
        };
      }
    | undefined;

  if (loading) {
    return <LoadingState label="Loading Reports & MIS…" />;
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <PageHeader
        title="Reports & MIS"
        description="Generate weekly, monthly, or consolidated status packs from approved database records. Edit commentary before saving. PDFs keep a frozen fact snapshot."
      />

      {error ? (
        <StatePanel tone="error" title="Reports error" description={error} />
      ) : null}
      {notice ? (
        <StatePanel tone="info" compact title="Report update" description={notice} />
      ) : null}

      <form
        className="border-border grid gap-4 border-b pb-6 sm:grid-cols-2"
        onSubmit={onGenerate}
      >
        <div className="space-y-2">
          <Label htmlFor="report-type">Report type</Label>
          <Select
            id="report-type"
            value={reportType}
            onChange={(event) =>
              setReportType(event.target.value as ReportType)
            }
          >
            <option value="weekly">Weekly Project Status</option>
            <option value="monthly">Monthly Project Status</option>
            <option value="consolidated">Consolidated summary</option>
          </Select>
        </div>
        {!scopedProjectId && reportType !== "consolidated" ? (
          <div className="space-y-2">
            <Label htmlFor="report-project">Project</Label>
            <Select
              id="report-project"
              value={projectId}
              onChange={(event) => setProjectId(event.target.value)}
              required
            >
              <option value="">Select project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </Select>
          </div>
        ) : (
          <div className="space-y-2">
            <Label>Scope</Label>
            <p className="text-foreground text-sm">
              {reportType === "consolidated"
                ? "All owned projects"
                : outlet?.project?.name || projectId || "Current project"}
            </p>
          </div>
        )}
        <div className="space-y-2">
          <Label htmlFor="period-start">Period start</Label>
          <Input
            id="period-start"
            type="date"
            value={periodStart}
            onChange={(event) => setPeriodStart(event.target.value)}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="period-end">Period end</Label>
          <Input
            id="period-end"
            type="date"
            value={periodEnd}
            onChange={(event) => setPeriodEnd(event.target.value)}
            required
          />
        </div>
        <div className="sm:col-span-2">
          <Button type="submit" disabled={busy}>
            {busy ? "Working…" : "Generate report"}
          </Button>
        </div>
      </form>

      {selected ? (
        <section className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                {selected.title}
              </h2>
              <p className="text-xs text-slate-500">
                {selected.report_type} · {selected.period_start} →{" "}
                {selected.period_end} · {selected.status}
                {selected.pdf_byte_size
                  ? ` · PDF ${selected.pdf_byte_size} bytes`
                  : ""}
              </p>
            </div>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => void onDownload()}
              >
                Download PDF
              </Button>
              <Button
                type="button"
                disabled={busy || !commentary.trim()}
                onClick={() => void onSaveCommentary()}
              >
                Save commentary
              </Button>
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="commentary">Editable commentary</Label>
            <Textarea
              id="commentary"
              className="min-h-40"
              value={commentary}
              onChange={(event) => setCommentary(event.target.value)}
            />
          </div>

          {snapshot ? (
            <div className="grid gap-3 text-sm text-slate-700 sm:grid-cols-3">
              <p>
                Open tasks: {snapshot.tasks?.open_count ?? 0} (overdue{" "}
                {snapshot.tasks?.overdue_count ?? 0})
              </p>
              <p>
                Critical RAID: {snapshot.raid?.critical_count ?? 0}
              </p>
              <p>
                POs: {snapshot.commercial?.purchase_orders?.length ?? 0} ·
                Invoices: {snapshot.commercial?.invoices?.length ?? 0}
              </p>
            </div>
          ) : null}

          {selected.gaps?.length ? (
            <ul className="space-y-1 text-xs text-amber-800">
              {selected.gaps.map((gap) => (
                <li key={gap}>Gap: {gap}</li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      <section className="space-y-3">
        <h3 className="text-base font-semibold tracking-tight">Report history</h3>
        {reports.length === 0 ? (
          <StatePanel
            compact
            title="No saved reports yet"
            description="Generate a weekly, monthly, or consolidated pack to start history."
          />
        ) : (
          <ul className="border-border divide-border divide-y rounded-lg border">
            {reports.map((report) => (
              <li
                key={report.id}
                className="flex flex-col gap-2 px-3 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{report.title}</p>
                  <p className="text-muted-foreground text-xs">
                    {report.report_type} · {report.period_start} →{" "}
                    {report.period_end}
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void openReport(report.id)}
                >
                  Open
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
