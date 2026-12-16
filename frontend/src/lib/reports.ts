import { apiFetch } from "@/lib/api";

export type ReportType = "weekly" | "monthly" | "consolidated";
export type ReportStatus = "draft" | "final";

export type ProjectReport = {
  id: string;
  owner_id: string;
  project_id: string | null;
  report_type: ReportType;
  title: string;
  period_start: string;
  period_end: string;
  generated_at: string | null;
  fact_snapshot: Record<string, unknown>;
  gaps: string[];
  commentary_draft: string | null;
  commentary_final: string | null;
  status: ReportStatus;
  storage_bucket: string;
  storage_path: string | null;
  pdf_byte_size: number | null;
  created_at: string | null;
  updated_at: string | null;
};

export async function generateReport(
  token: string,
  payload: {
    report_type: ReportType;
    project_id?: string | null;
    period_start: string;
    period_end: string;
    title?: string;
  },
): Promise<ProjectReport> {
  return apiFetch("/api/reports/generate", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listReports(
  token: string,
  params?: { project_id?: string; report_type?: string },
): Promise<{ items: ProjectReport[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.project_id) query.set("project_id", params.project_id);
  if (params?.report_type) query.set("report_type", params.report_type);
  const suffix = query.toString() ? `?${query}` : "";
  return apiFetch(`/api/reports${suffix}`, { token });
}

export async function getReport(
  token: string,
  reportId: string,
): Promise<ProjectReport> {
  return apiFetch(`/api/reports/${reportId}`, { token });
}

export async function updateReportCommentary(
  token: string,
  reportId: string,
  payload: { commentary_final: string; status?: ReportStatus },
): Promise<ProjectReport> {
  return apiFetch(`/api/reports/${reportId}/commentary`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function getReportDownloadUrl(
  token: string,
  reportId: string,
): Promise<{ report_id: string; url: string; expires_in: number }> {
  return apiFetch(`/api/reports/${reportId}/download-url`, { token });
}

export function reportPdfPath(reportId: string): string {
  const base =
    import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ||
    "http://localhost:8000";
  return `${base}/api/reports/${reportId}/pdf`;
}
