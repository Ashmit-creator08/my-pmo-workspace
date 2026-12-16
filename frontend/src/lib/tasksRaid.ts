import { apiFetch } from "@/lib/api";

export type TaskPriority = "low" | "medium" | "high" | "critical";
export type TaskStatus =
  "todo" | "in_progress" | "blocked" | "done" | "cancelled";

export type RaidType = "risk" | "assumption" | "issue" | "dependency";
export type Severity = "low" | "medium" | "high" | "critical";
export type Probability = "low" | "medium" | "high";
export type RaidStatus = "open" | "in_progress" | "mitigated" | "closed";
export type MilestoneStatus = "upcoming" | "completed" | "missed";

export type Task = {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  owner_name: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  start_date: string | null;
  due_date: string | null;
  completion_date: string | null;
  notes: string | null;
  is_overdue: boolean;
  created_at: string | null;
  updated_at: string | null;
};

export type RaidItem = {
  id: string;
  project_id: string;
  raid_type: RaidType;
  title: string;
  description: string | null;
  severity: Severity;
  probability: Probability | null;
  owner_name: string | null;
  identified_date: string | null;
  target_resolution_date: string | null;
  mitigation_plan: string | null;
  status: RaidStatus;
  comments: string | null;
  is_critical: boolean;
  is_overdue: boolean;
  created_at: string | null;
  updated_at: string | null;
};

export type Milestone = {
  id: string;
  project_id: string;
  title: string;
  due_date: string | null;
  status: MilestoneStatus;
  notes: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type TaskInput = {
  project_id: string;
  title: string;
  description?: string | null;
  owner_name?: string | null;
  priority?: TaskPriority;
  status?: TaskStatus;
  start_date?: string | null;
  due_date?: string | null;
  completion_date?: string | null;
  notes?: string | null;
};

export type RaidInput = {
  project_id: string;
  raid_type: RaidType;
  title: string;
  description?: string | null;
  severity?: Severity;
  probability?: Probability | null;
  owner_name?: string | null;
  identified_date?: string | null;
  target_resolution_date?: string | null;
  mitigation_plan?: string | null;
  status?: RaidStatus;
  comments?: string | null;
};

export type MilestoneInput = {
  project_id: string;
  title: string;
  due_date?: string | null;
  status?: MilestoneStatus;
  notes?: string | null;
};

export const TASK_STATUS_OPTIONS = [
  { value: "todo", label: "To do" },
  { value: "in_progress", label: "In progress" },
  { value: "blocked", label: "Blocked" },
  { value: "done", label: "Done" },
  { value: "cancelled", label: "Cancelled" },
] as const;

export const TASK_PRIORITY_OPTIONS = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
] as const;

export const RAID_TYPE_OPTIONS = [
  { value: "risk", label: "Risk" },
  { value: "assumption", label: "Assumption" },
  { value: "issue", label: "Issue" },
  { value: "dependency", label: "Dependency" },
] as const;

export const SEVERITY_OPTIONS = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
] as const;

export const RAID_STATUS_OPTIONS = [
  { value: "open", label: "Open" },
  { value: "in_progress", label: "In progress" },
  { value: "mitigated", label: "Mitigated" },
  { value: "closed", label: "Closed" },
] as const;

function toQuery(params: Record<string, string | boolean | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "" || value === false) continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function listTasks(
  token: string,
  params: {
    project_id?: string;
    q?: string;
    status?: string;
    priority?: string;
    overdue?: boolean;
  } = {},
) {
  return apiFetch<{ items: Task[]; total: number }>(
    `/api/tasks${toQuery(params)}`,
    { token },
  );
}

export function createTask(token: string, payload: TaskInput) {
  return apiFetch<Task>("/api/tasks", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateTask(
  token: string,
  taskId: string,
  payload: Partial<TaskInput>,
) {
  return apiFetch<Task>(`/api/tasks/${taskId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deleteTask(token: string, taskId: string) {
  return apiFetch<void>(`/api/tasks/${taskId}`, {
    method: "DELETE",
    token,
  });
}

export function listRaid(
  token: string,
  params: {
    project_id?: string;
    q?: string;
    raid_type?: string;
    status?: string;
    severity?: string;
    critical?: boolean;
    overdue?: boolean;
  } = {},
) {
  return apiFetch<{ items: RaidItem[]; total: number }>(
    `/api/raid${toQuery(params)}`,
    { token },
  );
}

export function createRaid(token: string, payload: RaidInput) {
  return apiFetch<RaidItem>("/api/raid", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateRaid(
  token: string,
  raidId: string,
  payload: Partial<RaidInput>,
) {
  return apiFetch<RaidItem>(`/api/raid/${raidId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deleteRaid(token: string, raidId: string) {
  return apiFetch<void>(`/api/raid/${raidId}`, {
    method: "DELETE",
    token,
  });
}

export function listMilestones(
  token: string,
  params: { project_id?: string; upcoming?: boolean } = {},
) {
  return apiFetch<{ items: Milestone[]; total: number }>(
    `/api/milestones${toQuery(params)}`,
    { token },
  );
}

export function createMilestone(token: string, payload: MilestoneInput) {
  return apiFetch<Milestone>("/api/milestones", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateMilestone(
  token: string,
  milestoneId: string,
  payload: Partial<MilestoneInput>,
) {
  return apiFetch<Milestone>(`/api/milestones/${milestoneId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deleteMilestone(token: string, milestoneId: string) {
  return apiFetch<void>(`/api/milestones/${milestoneId}`, {
    method: "DELETE",
    token,
  });
}
