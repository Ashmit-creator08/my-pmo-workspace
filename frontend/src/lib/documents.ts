import { apiFetch } from "@/lib/api";

export type DocumentCategory =
  | "project_status"
  | "meeting_minutes"
  | "project_plan"
  | "sow_contract"
  | "brd_requirements"
  | "risk_register"
  | "financial_commercial"
  | "invoice_po"
  | "sop"
  | "technical_document"
  | "other";

export type ProcessingStatus =
  | "pending"
  | "processing"
  | "ready"
  | "failed"
  | "ready_partial";

export type CandidateEntityType =
  | "task"
  | "risk"
  | "issue"
  | "assumption"
  | "dependency"
  | "milestone"
  | "decision"
  | "action_item"
  | "note"
  | "commercial"
  | "invoice"
  | "project_update"
  | "process_observation";

export type CandidateStatus = "pending" | "approved" | "rejected" | "edited";

export type ProjectDocument = {
  id: string;
  owner_id: string;
  project_id: string;
  category: DocumentCategory;
  description: string | null;
  original_filename: string;
  content_type: string;
  file_extension: string;
  byte_size: number;
  storage_bucket: string;
  storage_path: string;
  source_kind: "upload" | "manual";
  processing_status: ProcessingStatus;
  processing_message: string | null;
  error_code: string | null;
  error_message: string | null;
  extracted_text: string | null;
  extraction_unsupported_reason: string | null;
  retry_count: number;
  is_current: boolean;
  indexing_status?: string;
  indexing_error?: string | null;
  indexed_chunk_count?: number;
  indexed_at?: string | null;
  pending_candidates: number;
  created_at: string | null;
  updated_at: string | null;
};

export type ManualUpdate = {
  id: string;
  owner_id: string;
  project_id: string;
  document_id: string | null;
  category: DocumentCategory;
  title: string | null;
  body: string;
  processing_status: ProcessingStatus;
  created_at: string | null;
  updated_at: string | null;
};

export type ExtractionCandidate = {
  id: string;
  document_id: string;
  project_id: string;
  owner_id: string;
  entity_type: CandidateEntityType;
  title: string;
  payload: Record<string, unknown>;
  source_locator: string | null;
  confidence: string | null;
  status: CandidateStatus;
  review_notes: string | null;
  approved_entity_id: string | null;
  approved_entity_table: string | null;
  content_hash: string | null;
  possible_duplicate_id: string | null;
  possible_duplicate_table: string | null;
  created_at: string | null;
  updated_at: string | null;
  reviewed_at: string | null;
};

export const DOCUMENT_CATEGORIES: {
  value: DocumentCategory;
  label: string;
}[] = [
  { value: "project_status", label: "Project Status" },
  { value: "meeting_minutes", label: "Meeting Minutes" },
  { value: "project_plan", label: "Project Plan" },
  { value: "sow_contract", label: "SOW / Contract" },
  { value: "brd_requirements", label: "BRD / Requirements" },
  { value: "risk_register", label: "Risk Register" },
  { value: "financial_commercial", label: "Financial / Commercial" },
  { value: "invoice_po", label: "Invoice / PO" },
  { value: "sop", label: "SOP" },
  { value: "technical_document", label: "Technical Document" },
  { value: "other", label: "Other" },
];

export const ALLOWED_EXTENSIONS =
  "PDF, DOCX, XLSX, PPTX, JPG/JPEG, PNG, TXT";

function toQuery(params: Record<string, string | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (!value) continue;
    search.set(key, value);
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function listDocuments(
  token: string,
  params: {
    project_id?: string;
    status?: string;
    category?: string;
  } = {},
) {
  return apiFetch<{ items: ProjectDocument[]; total: number }>(
    `/api/documents${toQuery(params)}`,
    { token },
  );
}

export async function uploadDocuments(
  token: string,
  payload: {
    project_id: string;
    category: DocumentCategory;
    description?: string;
    files: File[];
  },
) {
  const form = new FormData();
  form.append("project_id", payload.project_id);
  form.append("category", payload.category);
  if (payload.description) form.append("description", payload.description);
  for (const file of payload.files) {
    form.append("files", file);
  }
  const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
  const response = await fetch(`${base}/api/documents/upload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      typeof data?.message === "string" ? data.message : "Upload failed",
    );
  }
  return data as {
    items: ProjectDocument[];
    errors: Array<{ filename: string; code: string; message: string }>;
  };
}

export function createManualUpdate(
  token: string,
  payload: {
    project_id: string;
    category: DocumentCategory;
    title?: string | null;
    body: string;
    description?: string | null;
  },
) {
  return apiFetch<ManualUpdate>("/api/documents/manual", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function listManualUpdates(
  token: string,
  params: { project_id?: string } = {},
) {
  return apiFetch<{ items: ManualUpdate[]; total: number }>(
    `/api/documents/manual${toQuery(params)}`,
    { token },
  );
}

export function retryDocument(token: string, documentId: string) {
  return apiFetch<ProjectDocument>(`/api/documents/${documentId}/retry`, {
    method: "POST",
    token,
  });
}

export function deleteDocument(token: string, documentId: string) {
  return apiFetch<void>(`/api/documents/${documentId}`, {
    method: "DELETE",
    token,
  });
}

export function getDownloadUrl(token: string, documentId: string) {
  return apiFetch<{ document_id: string; url: string; expires_in: number }>(
    `/api/documents/${documentId}/download-url`,
    { token },
  );
}

export function listCandidates(
  token: string,
  params: {
    project_id?: string;
    document_id?: string;
    status?: string;
  } = {},
) {
  return apiFetch<{ items: ExtractionCandidate[]; total: number }>(
    `/api/extractions/candidates${toQuery({
      project_id: params.project_id,
      document_id: params.document_id,
      status: params.status ?? "pending",
    })}`,
    { token },
  );
}

export function updateCandidate(
  token: string,
  candidateId: string,
  payload: {
    title?: string;
    entity_type?: CandidateEntityType;
    payload?: Record<string, unknown>;
    review_notes?: string | null;
  },
) {
  return apiFetch<ExtractionCandidate>(
    `/api/extractions/candidates/${candidateId}`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    },
  );
}

export function approveCandidate(
  token: string,
  candidateId: string,
  options: {
    edits?: {
      title?: string;
      entity_type?: CandidateEntityType;
      payload?: Record<string, unknown>;
    };
    link_existing_id?: string;
    link_existing_table?: string;
    force_create?: boolean;
  } = {},
) {
  return apiFetch<ExtractionCandidate>(
    `/api/extractions/candidates/${candidateId}/approve`,
    {
      method: "POST",
      token,
      body: JSON.stringify(options),
    },
  );
}

export function rejectCandidate(
  token: string,
  candidateId: string,
  reviewNotes?: string,
) {
  return apiFetch<ExtractionCandidate>(
    `/api/extractions/candidates/${candidateId}/reject`,
    {
      method: "POST",
      token,
      body: JSON.stringify({ review_notes: reviewNotes ?? null }),
    },
  );
}
