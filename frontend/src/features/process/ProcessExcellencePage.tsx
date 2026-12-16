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
import { listProjects, type Project } from "@/lib/projects";
import {
  PROCESS_PRIORITY_OPTIONS,
  PROCESS_SECTIONS,
  PROCESS_STATUS_OPTIONS,
  createProcessRecord,
  deleteProcessRecord,
  listProcessRecords,
  updateProcessRecord,
  type ProcessInput,
  type ProcessPriority,
  type ProcessRecord,
  type ProcessRecordType,
  type ProcessStatus,
} from "@/lib/process";
import { listRaid, type RaidItem } from "@/lib/tasksRaid";
import { cn } from "@/lib/utils";

function emptyForm(
  recordType: ProcessRecordType,
  projectId = "",
): ProcessInput {
  return {
    project_id: projectId,
    record_type: recordType,
    title: "",
    description: "",
    owner_name: "",
    priority: "medium",
    target_date: null,
    status: "open",
    notes: "",
    document_reference: "",
    linked_raid_id: null,
  };
}

export function ProcessExcellencePage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [section, setSection] = useState<ProcessRecordType>("sop");
  const [projects, setProjects] = useState<Project[]>([]);
  const [issues, setIssues] = useState<RaidItem[]>([]);
  const [items, setItems] = useState<ProcessRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [form, setForm] = useState<ProcessInput>(
    emptyForm("sop", scopedProjectId || ""),
  );
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const sectionMeta = useMemo(
    () => PROCESS_SECTIONS.find((item) => item.value === section)!,
    [section],
  );

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [records, projectResult, raidResult] = await Promise.all([
        listProcessRecords(session.access_token, {
          project_id: scopedProjectId,
          record_type: section,
          q: q.trim() || undefined,
          status: status || undefined,
          priority: priority || undefined,
        }),
        scopedProjectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: true }),
        listRaid(session.access_token, {
          project_id: scopedProjectId,
          raid_type: "issue",
        }),
      ]);
      setItems(records.items);
      if (!scopedProjectId) setProjects(projectResult.items);
      setIssues(raidResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load process records",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, scopedProjectId, section, q, status, priority]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setEditingId(null);
    setForm(emptyForm(section, scopedProjectId || form.project_id));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [section, scopedProjectId]);

  function projectName(id: string) {
    return (
      projects.find((project) => project.id === id)?.name || id.slice(0, 8)
    );
  }

  function issueTitle(id: string | null) {
    if (!id) return null;
    return issues.find((issue) => issue.id === id)?.title || id.slice(0, 8);
  }

  function startEdit(record: ProcessRecord) {
    setEditingId(record.id);
    setForm({
      project_id: record.project_id,
      record_type: record.record_type,
      title: record.title,
      description: record.description,
      owner_name: record.owner_name,
      priority: record.priority,
      target_date: record.target_date,
      status: record.status,
      notes: record.notes,
      document_reference: record.document_reference,
      linked_raid_id: record.linked_raid_id,
    });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyForm(section, scopedProjectId || ""));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: ProcessInput = {
      ...form,
      record_type: section,
      description: form.description || null,
      owner_name: form.owner_name || null,
      notes: form.notes || null,
      document_reference: form.document_reference || null,
      target_date: form.target_date || null,
      linked_raid_id:
        section === "gap" || section === "rca"
          ? form.linked_raid_id || null
          : null,
    };
    try {
      if (editingId) {
        await updateProcessRecord(session.access_token, editingId, payload);
      } else {
        await createProcessRecord(session.access_token, payload);
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onDelete(recordId: string) {
    if (!session?.access_token) return;
    try {
      await deleteProcessRecord(session.access_token, recordId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  const showIssueLink = section === "gap" || section === "rca";
  const projectScopedIssues = scopedProjectId
    ? issues.filter((issue) => issue.project_id === scopedProjectId)
    : issues.filter((issue) => issue.project_id === form.project_id);

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">
          Process Excellence
        </h2>
        <p className="text-muted-foreground mt-1 text-sm">
          Simple registers for SOPs, gaps, RCA, CAPA, improvements, and lessons
          learned. No workflow engine — just searchable project-linked records.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {PROCESS_SECTIONS.map((item) => (
          <button
            key={item.value}
            type="button"
            className={cn(
              "border-b-2 px-3 py-2 text-sm transition-colors",
              section === item.value
                ? "border-primary text-primary font-medium"
                : "text-muted-foreground hover:text-foreground border-transparent",
            )}
            onClick={() => setSection(item.value)}
          >
            {item.label}
          </button>
        ))}
      </div>

      <StatePanel title={sectionMeta.label} description={sectionMeta.summary} />

      <div className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-3">
        <Input
          placeholder={`Search ${sectionMeta.label.toLowerCase()}…`}
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          <option value="">All statuses</option>
          {PROCESS_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={priority}
          onChange={(event) => setPriority(event.target.value)}
        >
          <option value="">All priorities</option>
          {PROCESS_PRIORITY_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <form
        onSubmit={onSubmit}
        className="border-border bg-card space-y-4 rounded-xl border p-4"
      >
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-semibold tracking-tight">
            {editingId
              ? `Edit ${sectionMeta.label}`
              : `New ${sectionMeta.label}`}
          </h3>
          {editingId ? (
            <Button type="button" variant="ghost" size="sm" onClick={resetForm}>
              Cancel edit
            </Button>
          ) : null}
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          {!scopedProjectId ? (
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="process-project">Project</Label>
              <select
                id="process-project"
                required
                className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                value={form.project_id}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    project_id: event.target.value,
                    linked_raid_id: null,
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

          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="process-title">Title</Label>
            <Input
              id="process-title"
              required
              value={form.title}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  title: event.target.value,
                }))
              }
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="process-owner">Owner</Label>
            <Input
              id="process-owner"
              value={form.owner_name ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  owner_name: event.target.value,
                }))
              }
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="process-priority">Priority / impact</Label>
            <select
              id="process-priority"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.priority}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  priority: event.target.value as ProcessPriority,
                }))
              }
            >
              {PROCESS_PRIORITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="process-status">Status</Label>
            <select
              id="process-status"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  status: event.target.value as ProcessStatus,
                }))
              }
            >
              {PROCESS_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="process-target">Target date</Label>
            <Input
              id="process-target"
              type="date"
              value={form.target_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  target_date: event.target.value || null,
                }))
              }
            />
          </div>

          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="process-description">Description</Label>
            <textarea
              id="process-description"
              className="border-input bg-background min-h-20 w-full rounded-md border px-3 py-2 text-sm"
              value={form.description ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  description: event.target.value,
                }))
              }
            />
          </div>

          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="process-doc">Document / attachment reference</Label>
            <Input
              id="process-doc"
              placeholder="Optional path, URL, or document id (Phase 6)"
              value={form.document_reference ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  document_reference: event.target.value,
                }))
              }
            />
          </div>

          {showIssueLink ? (
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="process-issue">Linked issue (optional)</Label>
              <select
                id="process-issue"
                className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                value={form.linked_raid_id ?? ""}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    linked_raid_id: event.target.value || null,
                  }))
                }
              >
                <option value="">No linked issue</option>
                {projectScopedIssues.map((issue) => (
                  <option key={issue.id} value={issue.id}>
                    {issue.title}
                  </option>
                ))}
              </select>
            </div>
          ) : null}

          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="process-notes">Notes</Label>
            <textarea
              id="process-notes"
              className="border-input bg-background min-h-16 w-full rounded-md border px-3 py-2 text-sm"
              value={form.notes ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  notes: event.target.value,
                }))
              }
            />
          </div>
        </div>

        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : editingId ? "Save record" : "Create record"}
        </Button>
      </form>

      {loading ? <LoadingState label="Loading process records…" /> : null}
      {error ? (
        <StatePanel tone="error" title="Process error" description={error} />
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <StatePanel
          title={`No ${sectionMeta.label.toLowerCase()} yet`}
          description="Create a record with project association. Filters and status tracking stay lightweight — no workflow engine."
        />
      ) : null}

      {!loading && items.length > 0 ? (
        <div className="border-border overflow-hidden rounded-lg border">
          <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="bg-muted/50 text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">Record</th>
                {!scopedProjectId ? (
                  <th className="px-4 py-3 font-medium">Project</th>
                ) : null}
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Priority</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((record) => (
                <tr key={record.id} className="border-border border-t">
                  <td className="px-4 py-3">
                    <div className="font-medium">{record.title}</div>
                    <div className="text-muted-foreground mt-1 text-xs">
                      {record.owner_name || "Unassigned"}
                      {record.target_date ? ` · due ${record.target_date}` : ""}
                      {record.linked_raid_id
                        ? ` · linked issue: ${issueTitle(record.linked_raid_id)}`
                        : ""}
                    </div>
                  </td>
                  {!scopedProjectId ? (
                    <td className="px-4 py-3">
                      {projectName(record.project_id)}
                    </td>
                  ) : null}
                  <td className="px-4 py-3">{record.status}</td>
                  <td className="px-4 py-3">{record.priority}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => startEdit(record)}
                      >
                        Edit
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => void onDelete(record.id)}
                      >
                        Delete
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      ) : null}
    </div>
  );
}
