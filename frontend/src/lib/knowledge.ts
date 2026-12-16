import { apiFetch } from "@/lib/api";
import type { ProjectDocument } from "@/lib/documents";

export type Citation = {
  document_id: string;
  filename: string;
  category: string | null;
  locator: string;
  chunk_id: string;
  chunk_index: number;
  project_id: string;
};

export type KnowledgeHit = {
  chunk_id: string;
  document_id: string;
  project_id: string;
  chunk_index: number;
  content_preview: string;
  score: number;
  match_type: string;
  citation: Citation;
};

export type KnowledgeSearchResponse = {
  project_id: string;
  query: string;
  hits: KnowledgeHit[];
  total: number;
  evidence_found: boolean;
  message: string | null;
};

export type ReindexResult = {
  document_id: string;
  indexing_status: string;
  chunk_count: number;
  error: string | null;
};

export async function searchKnowledge(
  token: string,
  payload: {
    project_id: string;
    query: string;
    k?: number;
    document_id?: string;
    current_only?: boolean;
  },
): Promise<KnowledgeSearchResponse> {
  return apiFetch<KnowledgeSearchResponse>("/api/knowledge/search", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listKnowledgeDocuments(
  token: string,
  params?: { project_id?: string; indexing_status?: string },
): Promise<{ items: ProjectDocument[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.project_id) query.set("project_id", params.project_id);
  if (params?.indexing_status) {
    query.set("indexing_status", params.indexing_status);
  }
  const suffix = query.toString() ? `?${query}` : "";
  return apiFetch(`/api/knowledge/documents${suffix}`, { token });
}

export async function reindexDocument(
  token: string,
  documentId: string,
): Promise<ReindexResult> {
  return apiFetch(`/api/knowledge/documents/${documentId}/reindex`, {
    method: "POST",
    token,
  });
}

export async function retryIndexDocument(
  token: string,
  documentId: string,
): Promise<ReindexResult> {
  return apiFetch(`/api/knowledge/documents/${documentId}/retry-index`, {
    method: "POST",
    token,
  });
}

export async function supersedeDocument(
  token: string,
  olderDocumentId: string,
  newerDocumentId: string,
): Promise<{ older: ProjectDocument; newer: ProjectDocument }> {
  return apiFetch(`/api/knowledge/documents/${olderDocumentId}/supersede`, {
    method: "POST",
    token,
    body: JSON.stringify({ newer_document_id: newerDocumentId }),
  });
}
