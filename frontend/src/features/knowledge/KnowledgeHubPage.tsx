import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
} from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { IndexingStatusBadge } from "@/components/status/StatusBadge";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import type { ProjectDocument } from "@/lib/documents";
import {
  listKnowledgeDocuments,
  reindexDocument,
  retryIndexDocument,
  searchKnowledge,
  type KnowledgeHit,
} from "@/lib/knowledge";
import { listProjects, type Project } from "@/lib/projects";

export function KnowledgeHubPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [projects, setProjects] = useState<Project[]>([]);
  const [documents, setDocuments] = useState<ProjectDocument[]>([]);
  const [projectId, setProjectId] = useState(scopedProjectId || "");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<KnowledgeHit[]>([]);
  const [searchMessage, setSearchMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [actingId, setActingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const scope = scopedProjectId || projectId || undefined;
      const [docs, projectResult] = await Promise.all([
        listKnowledgeDocuments(session.access_token, {
          project_id: scope,
        }),
        scopedProjectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: true }),
      ]);
      setDocuments(docs.items);
      if (!scopedProjectId) setProjects(projectResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load Knowledge Hub",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, scopedProjectId, projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (scopedProjectId) setProjectId(scopedProjectId);
  }, [scopedProjectId]);

  // Poll while any document is indexing (background job on the API).
  useEffect(() => {
    const indexing = documents.some((doc) => doc.indexing_status === "indexing");
    if (!indexing || !session?.access_token) return;
    const timer = window.setInterval(() => {
      void load();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [documents, session?.access_token, load]);

  async function onSearch(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token || !projectId || !query.trim()) return;
    setSearching(true);
    setError(null);
    setSearchMessage(null);
    try {
      const result = await searchKnowledge(session.access_token, {
        project_id: projectId,
        query: query.trim(),
        k: 5,
        current_only: true,
      });
      setHits(result.hits);
      setSearchMessage(
        result.evidence_found
          ? null
          : result.message || "No matching passages for this project.",
      );
    } catch (err) {
      setHits([]);
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Search failed",
      );
    } finally {
      setSearching(false);
    }
  }

  async function onReindex(documentId: string, retry: boolean) {
    if (!session?.access_token) return;
    setActingId(documentId);
    setNotice(null);
    setError(null);
    try {
      const result = retry
        ? await retryIndexDocument(session.access_token, documentId)
        : await reindexDocument(session.access_token, documentId);
      setNotice(
        result.indexing_status === "indexing"
          ? result.error ||
              "Indexing started. This page will refresh automatically."
          : result.error
            ? `Indexing ${result.indexing_status}: ${result.error}`
            : `Indexed ${result.chunk_count} chunk(s)`,
      );
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Re-index failed",
      );
      await load();
    } finally {
      setActingId(null);
    }
  }

  function projectName(id: string) {
    return (
      projects.find((project) => project.id === id)?.name ||
      outlet?.project?.name ||
      id.slice(0, 8)
    );
  }

  if (loading) {
    return <LoadingState label="Loading Knowledge Hub…" />;
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <PageHeader
        title="Knowledge Hub"
        description="Search indexed project documents. Results stay project-scoped and include source citations (document + page/section)."
      />

      {error ? (
        <StatePanel tone="error" title="Knowledge Hub error" description={error} />
      ) : null}
      {notice ? (
        <StatePanel tone="info" compact title="Indexing update" description={notice} />
      ) : null}

      <section className="border-border space-y-4 border-b pb-6">
        <h3 className="text-base font-semibold tracking-tight">Search</h3>
        <form className="flex flex-col gap-4" onSubmit={onSearch}>
          {!scopedProjectId ? (
            <div className="space-y-2">
              <Label htmlFor="kh-project">Project</Label>
              <Select
                id="kh-project"
                value={projectId}
                onChange={(event) => {
                  setProjectId(event.target.value);
                  setHits([]);
                }}
                required
              >
                <option value="">Select a project</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </Select>
            </div>
          ) : (
            <p className="text-muted-foreground text-sm">
              Project scope:{" "}
              <span className="text-foreground font-medium">
                {outlet?.project?.name || projectId}
              </span>
            </p>
          )}
          <div className="space-y-2">
            <Label htmlFor="kh-query">Question or keywords</Label>
            <Input
              id="kh-query"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. go-live date, PO-ALPHA-100"
              required
            />
          </div>
          <div>
            <Button type="submit" disabled={searching || !projectId}>
              {searching ? "Searching…" : "Search project knowledge"}
            </Button>
          </div>
        </form>

        {searchMessage ? (
          <StatePanel
            compact
            tone="info"
            title="No matching evidence"
            description={searchMessage}
          />
        ) : null}

        {hits.length > 0 ? (
          <ul className="space-y-4">
            {hits.map((hit) => (
              <li
                key={hit.chunk_id}
                className="border-border space-y-2 border-b pb-4 last:border-0"
              >
                <p className="text-sm leading-relaxed">{hit.content_preview}</p>
                <p className="text-muted-foreground text-xs">
                  Source: {hit.citation.filename} · {hit.citation.locator} ·{" "}
                  {hit.match_type} · score {hit.score.toFixed(3)}
                </p>
              </li>
            ))}
          </ul>
        ) : null}
      </section>

      <section className="space-y-4">
        <div className="flex items-end justify-between gap-4">
          <h3 className="text-base font-semibold tracking-tight">
            Documents & RAG status
          </h3>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void load()}
          >
            Refresh
          </Button>
        </div>
        {documents.length === 0 ? (
          <StatePanel
            compact
            title="No documents in this scope"
            description="Upload files in Data Upload Centre, then re-index here if needed."
          />
        ) : (
          <ul className="border-border divide-border divide-y rounded-lg border">
            {documents.map((doc) => (
              <li
                key={doc.id}
                className="flex flex-col gap-3 px-3 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 space-y-1.5">
                  <p className="truncate text-sm font-medium">
                    {doc.original_filename}
                    {!doc.is_current ? (
                      <span className="text-muted-foreground ml-2 text-xs font-normal">
                        (superseded)
                      </span>
                    ) : null}
                  </p>
                  <div className="text-muted-foreground flex flex-wrap items-center gap-2 text-xs">
                    <span>
                      {projectName(doc.project_id)} · {doc.category}
                    </span>
                    <IndexingStatusBadge
                      status={doc.indexing_status}
                      chunkCount={doc.indexed_chunk_count}
                    />
                  </div>
                  {doc.indexing_error ? (
                    <p className="text-destructive text-xs">
                      {doc.indexing_error}
                    </p>
                  ) : null}
                </div>
                <div className="flex shrink-0 gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={actingId === doc.id}
                    onClick={() => void onReindex(doc.id, false)}
                  >
                    Re-index
                  </Button>
                  {doc.indexing_status === "failed" ||
                  doc.indexing_status === "indexing" ? (
                    <Button
                      type="button"
                      size="sm"
                      disabled={actingId === doc.id}
                      onClick={() => void onReindex(doc.id, true)}
                    >
                      {doc.indexing_status === "indexing"
                        ? "Restart index"
                        : "Retry index"}
                    </Button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
