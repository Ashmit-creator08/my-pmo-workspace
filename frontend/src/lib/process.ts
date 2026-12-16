import { apiFetch } from "@/lib/api";

export type ProcessRecordType =
  "sop" | "gap" | "rca" | "capa" | "improvement" | "lesson";

export type ProcessPriority = "low" | "medium" | "high" | "critical";
export type ProcessStatus = "open" | "in_progress" | "closed";

export type ProcessRecord = {
  id: string;
  project_id: string;
  record_type: ProcessRecordType;
  title: string;
  description: string | null;
  owner_name: string | null;
  priority: ProcessPriority;
  target_date: string | null;
  status: ProcessStatus;
  notes: string | null;
  document_reference: string | null;
  linked_raid_id: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type ProcessInput = {
  project_id: string;
  record_type: ProcessRecordType;
  title: string;
  description?: string | null;
  owner_name?: string | null;
  priority?: ProcessPriority;
  target_date?: string | null;
  status?: ProcessStatus;
  notes?: string | null;
  document_reference?: string | null;
  linked_raid_id?: string | null;
};

export const PROCESS_SECTIONS: {
  value: ProcessRecordType;
  label: string;
  summary: string;
}[] = [
  {
    value: "sop",
    label: "SOP Repository",
    summary: "Standard operating procedures and controlled process docs.",
  },
  {
    value: "gap",
    label: "Process Gap Register",
    summary: "Known process gaps and missing controls.",
  },
  {
    value: "rca",
    label: "Root Cause Analysis",
    summary: "RCA records for incidents and recurring failures.",
  },
  {
    value: "capa",
    label: "CAPA",
    summary: "Corrective and preventive actions.",
  },
  {
    value: "improvement",
    label: "Improvement Initiatives",
    summary: "Process improvement initiatives underway.",
  },
  {
    value: "lesson",
    label: "Lessons Learned",
    summary: "Reusable lessons from delivery and operations.",
  },
];

export const PROCESS_PRIORITY_OPTIONS = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
] as const;

export const PROCESS_STATUS_OPTIONS = [
  { value: "open", label: "Open" },
  { value: "in_progress", label: "In progress" },
  { value: "closed", label: "Closed" },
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

export function listProcessRecords(
  token: string,
  params: {
    project_id?: string;
    q?: string;
    record_type?: string;
    status?: string;
    priority?: string;
  } = {},
) {
  return apiFetch<{ items: ProcessRecord[]; total: number }>(
    `/api/process${toQuery(params)}`,
    { token },
  );
}

export function createProcessRecord(token: string, payload: ProcessInput) {
  return apiFetch<ProcessRecord>("/api/process", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateProcessRecord(
  token: string,
  recordId: string,
  payload: Partial<ProcessInput>,
) {
  return apiFetch<ProcessRecord>(`/api/process/${recordId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export function deleteProcessRecord(token: string, recordId: string) {
  return apiFetch<void>(`/api/process/${recordId}`, {
    method: "DELETE",
    token,
  });
}
