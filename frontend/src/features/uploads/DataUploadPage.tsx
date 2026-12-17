import {
  useCallback,
  useEffect,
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
import { ExtractionReviewPanel } from "@/features/uploads/review/ExtractionReviewPanel";
import {
  ALLOWED_EXTENSIONS,
  DOCUMENT_CATEGORIES,
  createManualUpdate,
  deleteDocument,
  getDownloadUrl,
  listCandidates,
  listDocuments,
  retryDocument,
  uploadDocuments,
  type DocumentCategory,
  type ExtractionCandidate,
  type ProjectDocument,
} from "@/lib/documents";
import { listProjects, type Project } from "@/lib/projects";
import { cn } from "@/lib/utils";

type Tab = "upload" | "manual" | "history" | "review";

export function DataUploadPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [tab, setTab] = useState<Tab>("upload");
  const [projects, setProjects] = useState<Project[]>([]);
  const [documents, setDocuments] = useState<ProjectDocument[]>([]);
  const [candidates, setCandidates] = useState<ExtractionCandidate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [projectId, setProjectId] = useState(scopedProjectId || "");
  const [category, setCategory] = useState<DocumentCategory>("other");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState<FileList | null>(null);
  const [manualTitle, setManualTitle] = useState("");
  const [manualBody, setManualBody] = useState("");

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    try {
      const scope = scopedProjectId || undefined;
      const [docs, cands, projectResult] = await Promise.all([
        listDocuments(session.access_token, { project_id: scope }),
        listCandidates(session.access_token, {
          project_id: scope,
          status: "pending",
        }),
        scopedProjectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: true }),
      ]);
      setDocuments(docs.items);
      setCandidates(cands.items);
      if (!scopedProjectId) setProjects(projectResult.items);
      setError(null);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load uploads";
      setError(message);
      throw err instanceof Error ? err : new Error(message);
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, scopedProjectId]);

  useEffect(() => {
    void load().catch(() => {
      /* error already stored in state */
    });
  }, [load]);

  useEffect(() => {
    if (scopedProjectId) setProjectId(scopedProjectId);
  }, [scopedProjectId]);

  function projectName(id: string) {
    return (
      projects.find((project) => project.id === id)?.name || id.slice(0, 8)
    );
  }

  async function onUpload(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token || !files?.length) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const result = await uploadDocuments(session.access_token, {
        project_id: scopedProjectId || projectId,
        category,
        description: description || undefined,
        files: Array.from(files),
      });
      const parts = [
        `${result.items.length} file(s) accepted`,
        ...(result.errors || []).map(
          (item) => `${item.filename}: ${item.message}`,
        ),
      ];
      setMessage(parts.join(" · "));
      setFiles(null);
      setDescription("");
      // Show accepted files immediately — refresh can fail on free-tier wake.
      if (result.items?.length) {
        setDocuments((prev) => {
          const byId = new Map(prev.map((doc) => [doc.id, doc]));
          for (const doc of result.items) byId.set(doc.id, doc);
          return Array.from(byId.values()).sort((a, b) =>
            (b.created_at || "").localeCompare(a.created_at || ""),
          );
        });
      }
      setTab("history");
      try {
        await load();
      } catch {
        setError(
          "Upload saved, but refreshing the list failed. Wait a few seconds and open Upload history again.",
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setSaving(false);
    }
  }

  async function onManual(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await createManualUpdate(session.access_token, {
        project_id: scopedProjectId || projectId,
        category,
        title: manualTitle || null,
        body: manualBody,
        description: description || null,
      });
      setManualTitle("");
      setManualBody("");
      setMessage("Manual update submitted for processing");
      await load();
      setTab("review");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Manual update failed");
    } finally {
      setSaving(false);
    }
  }

  async function onRetry(documentId: string) {
    if (!session?.access_token) return;
    try {
      await retryDocument(session.access_token, documentId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed");
    }
  }

  async function onDownload(documentId: string) {
    if (!session?.access_token) return;
    try {
      const result = await getDownloadUrl(session.access_token, documentId);
      window.open(result.url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    }
  }

  async function onDelete(doc: ProjectDocument) {
    if (!session?.access_token) return;
    const ok = window.confirm(
      `Delete “${doc.original_filename}”? This removes the file, extraction candidates, and search index for it.`,
    );
    if (!ok) return;
    setError(null);
    setMessage(null);
    try {
      await deleteDocument(session.access_token, doc.id);
      setMessage(`Deleted ${doc.original_filename}`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">
          Data Upload Centre
        </h2>
        <p className="text-muted-foreground mt-1 text-sm">
          Upload {ALLOWED_EXTENSIONS}, or paste a manual update. Extracted
          candidates require explicit approve before structured records change.
          Uploaded files are never executed.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["upload", "Upload files"],
            ["manual", "Manual update"],
            ["history", "Upload history"],
            ["review", "Extraction review"],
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
            {value === "review" && candidates.length
              ? ` (${candidates.length})`
              : ""}
          </button>
        ))}
      </div>

      {error ? (
        <StatePanel
          tone="error"
          title={
            error.toLowerCase().includes("refreshing the list")
              ? "Refresh warning"
              : "Upload error"
          }
          description={error}
        />
      ) : null}
      {message ? (
        <StatePanel title="Status" description={message} />
      ) : null}

      {loading ? <LoadingState label="Loading Data Upload Centre…" /> : null}

      {!loading && (tab === "upload" || tab === "manual") ? (
        <form
          onSubmit={tab === "upload" ? onUpload : onManual}
          className="border-border bg-card space-y-4 rounded-xl border p-4"
        >
          <div className="grid gap-3 md:grid-cols-2">
            {!scopedProjectId ? (
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="upload-project">Project</Label>
                <select
                  id="upload-project"
                  required
                  className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                  value={projectId}
                  onChange={(event) => setProjectId(event.target.value)}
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
              <Label htmlFor="upload-category">Category</Label>
              <select
                id="upload-category"
                className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                value={category}
                onChange={(event) =>
                  setCategory(event.target.value as DocumentCategory)
                }
              >
                {DOCUMENT_CATEGORIES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="upload-description">Description</Label>
              <Input
                id="upload-description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>

            {tab === "upload" ? (
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="upload-files">Files (one or more)</Label>
                <Input
                  id="upload-files"
                  type="file"
                  multiple
                  accept=".pdf,.docx,.xlsx,.pptx,.jpg,.jpeg,.png,.txt"
                  onChange={(event) => setFiles(event.target.files)}
                />
                <p className="text-muted-foreground text-xs">
                  Allowed: {ALLOWED_EXTENSIONS}. Max size from server config.
                </p>
              </div>
            ) : (
              <>
                <div className="space-y-2 md:col-span-2">
                  <Label htmlFor="manual-title">Title</Label>
                  <Input
                    id="manual-title"
                    value={manualTitle}
                    onChange={(event) => setManualTitle(event.target.value)}
                  />
                </div>
                <div className="space-y-2 md:col-span-2">
                  <Label htmlFor="manual-body">Pasted text</Label>
                  <textarea
                    id="manual-body"
                    required
                    className="border-input bg-background min-h-40 w-full rounded-md border px-3 py-2 text-sm"
                    value={manualBody}
                    onChange={(event) => setManualBody(event.target.value)}
                    placeholder="Paste meeting notes, status update, or other project text…"
                  />
                </div>
              </>
            )}
          </div>
          <Button type="submit" disabled={saving}>
            {saving
              ? "Submitting…"
              : tab === "upload"
                ? "Upload & process"
                : "Submit manual update"}
          </Button>
        </form>
      ) : null}

      {!loading && tab === "history" ? (
        <div className="border-border overflow-hidden rounded-lg border">
          <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="text-muted-foreground">
              <tr>
                <th className="px-4 py-2 font-medium">File</th>
                {!scopedProjectId ? (
                  <th className="px-4 py-2 font-medium">Project</th>
                ) : null}
                <th className="px-4 py-2 font-medium">Status</th>
                <th className="px-4 py-2 font-medium">Details</th>
                <th className="px-4 py-2 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {documents.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="text-muted-foreground px-4 py-6 text-center"
                  >
                    No uploads yet.
                  </td>
                </tr>
              ) : (
                documents.map((doc) => (
                  <tr key={doc.id} className="border-t align-top">
                    <td className="px-4 py-2">
                      <div className="font-medium">{doc.original_filename}</div>
                      <div className="text-muted-foreground text-xs">
                        {doc.source_kind} · {doc.category} · {doc.byte_size}{" "}
                        bytes
                      </div>
                    </td>
                    {!scopedProjectId ? (
                      <td className="px-4 py-2">
                        {projectName(doc.project_id)}
                      </td>
                    ) : null}
                    <td className="px-4 py-2">{doc.processing_status}</td>
                    <td className="px-4 py-2">
                      {doc.extraction_unsupported_reason ||
                        doc.error_message ||
                        doc.processing_message ||
                        "—"}
                      {doc.pending_candidates ? (
                        <div className="text-muted-foreground text-xs">
                          {doc.pending_candidates} pending candidate(s)
                        </div>
                      ) : null}
                    </td>
                    <td className="px-4 py-2">
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => void onDownload(doc.id)}
                        >
                          Signed download
                        </Button>
                        {doc.processing_status === "failed" ||
                        doc.processing_status === "ready_partial" ||
                        doc.processing_status === "pending" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => void onRetry(doc.id)}
                          >
                            Retry
                          </Button>
                        ) : null}
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="text-red-700 hover:text-red-800"
                          onClick={() => void onDelete(doc)}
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
      ) : null}

      {!loading && tab === "review" && session?.access_token ? (
        <ExtractionReviewPanel
          token={session.access_token}
          candidates={candidates}
          onChanged={load}
          onError={setError}
        />
      ) : null}
    </div>
  );
}
