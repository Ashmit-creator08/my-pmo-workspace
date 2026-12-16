import { apiFetch } from "@/lib/api";

export type ProjectStatus =
  "planning" | "active" | "on_hold" | "completed" | "cancelled";

export type ProjectHealth = "red" | "amber" | "green" | "not_assessed";

export type Project = {
  id: string;
  owner_id: string;
  name: string;
  client: string | null;
  description: string | null;
  objectives: string | null;
  scope: string | null;
  project_manager: string | null;
  start_date: string | null;
  end_date: string | null;
  status: ProjectStatus;
  health: ProjectHealth;
  category: string | null;
  stakeholders: string | null;
  notes: string | null;
  archived_at: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type ProjectInput = {
  name: string;
  client?: string | null;
  description?: string | null;
  objectives?: string | null;
  scope?: string | null;
  project_manager?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  status?: ProjectStatus;
  health?: ProjectHealth;
  category?: string | null;
  stakeholders?: string | null;
  notes?: string | null;
};

export type ProjectListResponse = {
  items: Project[];
  total: number;
};

export type DashboardResponse = {
  scope: {
    project_id: string | null;
    include_archived: boolean;
  };
  projects: {
    total: number;
    active: number;
    archived: number;
    by_status: Record<string, number>;
    by_health: Record<string, number>;
  };
  project_summaries: Project[];
  tasks: {
    available: boolean;
    message: string;
    open: number;
    overdue: number;
  };
  raid: {
    available: boolean;
    message: string;
    critical_open: number;
  };
  milestones: {
    available: boolean;
    message: string;
    upcoming: Array<{
      id?: string;
      project_id?: string;
      title?: string;
      due_date?: string | null;
      status?: string;
    }>;
  };
  process: {
    available: boolean;
    message: string;
    open_high_impact: number;
  };
  updates: {
    available: boolean;
    message: string;
    recent_approved: unknown[];
  };
  commercial: {
    available: boolean;
    message: string;
    pending_items: number;
    overdue_items: number;
    by_currency: Array<{
      currency?: string;
      po_value?: string;
      invoiced_amount?: string;
      amount_paid?: string;
      outstanding_amount?: string;
      po_balance?: string;
      utilisation_pct?: number | null;
    }>;
    ageing: Array<{
      bucket?: string;
      count?: number;
      outstanding_by_currency?: Record<string, string>;
    }>;
  };
  documents: {
    available: boolean;
    message: string;
    recent: Array<{
      id?: string;
      project_id?: string;
      filename?: string;
      status?: string;
      pending_candidates?: number;
      created_at?: string | null;
    }>;
    processing_alerts: number;
    pending_reviews: number;
  };
  last_updated_at: string | null;
};

export const PROJECT_STATUS_OPTIONS: { value: ProjectStatus; label: string }[] =
  [
    { value: "planning", label: "Planning" },
    { value: "active", label: "Active" },
    { value: "on_hold", label: "On hold" },
    { value: "completed", label: "Completed" },
    { value: "cancelled", label: "Cancelled" },
  ];

export const PROJECT_HEALTH_OPTIONS: { value: ProjectHealth; label: string }[] =
  [
    { value: "not_assessed", label: "Not assessed" },
    { value: "green", label: "Green" },
    { value: "amber", label: "Amber" },
    { value: "red", label: "Red" },
  ];

export function listProjects(
  token: string,
  params: {
    q?: string;
    status?: string;
    health?: string;
    include_archived?: boolean;
  } = {},
): Promise<ProjectListResponse> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.status) search.set("status", params.status);
  if (params.health) search.set("health", params.health);
  if (params.include_archived) search.set("include_archived", "true");
  const query = search.toString();
  return apiFetch<ProjectListResponse>(
    `/api/projects${query ? `?${query}` : ""}`,
    { token },
  );
}

export function getProject(token: string, projectId: string): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${projectId}`, { token });
}

export function createProject(
  token: string,
  payload: ProjectInput,
): Promise<Project> {
  return apiFetch<Project>("/api/projects", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateProject(
  token: string,
  projectId: string,
  payload: Partial<ProjectInput>,
): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${projectId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function archiveProject(
  token: string,
  projectId: string,
): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${projectId}/archive`, {
    method: "POST",
    token,
  });
}

export function unarchiveProject(
  token: string,
  projectId: string,
): Promise<Project> {
  return apiFetch<Project>(`/api/projects/${projectId}/unarchive`, {
    method: "POST",
    token,
  });
}

export function getDashboard(
  token: string,
  params: { project_id?: string; include_archived?: boolean } = {},
): Promise<DashboardResponse> {
  const search = new URLSearchParams();
  if (params.project_id) search.set("project_id", params.project_id);
  if (params.include_archived) search.set("include_archived", "true");
  const query = search.toString();
  return apiFetch<DashboardResponse>(
    `/api/dashboard${query ? `?${query}` : ""}`,
    { token },
  );
}
