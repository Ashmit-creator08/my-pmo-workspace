import { useCallback, useEffect, useState, type FormEvent } from "react";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import { listProjects, type Project } from "@/lib/projects";
import {
  createRaid,
  deleteRaid,
  listRaid,
  RAID_STATUS_OPTIONS,
  RAID_TYPE_OPTIONS,
  SEVERITY_OPTIONS,
  updateRaid,
  type Probability,
  type RaidInput,
  type RaidItem,
  type RaidStatus,
  type RaidType,
  type Severity,
} from "@/lib/tasksRaid";
import { cn } from "@/lib/utils";

type RaidPanelProps = {
  projectId?: string;
};

const emptyRaid = (projectId = ""): RaidInput => ({
  project_id: projectId,
  raid_type: "risk",
  title: "",
  description: "",
  severity: "medium",
  probability: null,
  owner_name: "",
  identified_date: null,
  target_resolution_date: null,
  mitigation_plan: "",
  status: "open",
  comments: "",
});

export function RaidPanel({ projectId }: RaidPanelProps) {
  const { session } = useAuth();
  const [projects, setProjects] = useState<Project[]>([]);
  const [items, setItems] = useState<RaidItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [raidType, setRaidType] = useState("");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [criticalOnly, setCriticalOnly] = useState(false);
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [form, setForm] = useState<RaidInput>(emptyRaid(projectId || ""));
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [raidResult, projectResult] = await Promise.all([
        listRaid(session.access_token, {
          project_id: projectId,
          q: q.trim() || undefined,
          raid_type: raidType || undefined,
          status: status || undefined,
          severity: severity || undefined,
          critical: criticalOnly || undefined,
          overdue: overdueOnly || undefined,
        }),
        projectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: true }),
      ]);
      setItems(raidResult.items);
      if (!projectId) setProjects(projectResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load RAID items",
      );
    } finally {
      setLoading(false);
    }
  }, [
    session?.access_token,
    projectId,
    q,
    raidType,
    status,
    severity,
    criticalOnly,
    overdueOnly,
  ]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (projectId) {
      setForm((current) => ({ ...current, project_id: projectId }));
    }
  }, [projectId]);

  function projectName(id: string) {
    return (
      projects.find((project) => project.id === id)?.name || id.slice(0, 8)
    );
  }

  function startEdit(item: RaidItem) {
    setEditingId(item.id);
    setForm({
      project_id: item.project_id,
      raid_type: item.raid_type,
      title: item.title,
      description: item.description,
      severity: item.severity,
      probability: item.probability,
      owner_name: item.owner_name,
      identified_date: item.identified_date,
      target_resolution_date: item.target_resolution_date,
      mitigation_plan: item.mitigation_plan,
      status: item.status,
      comments: item.comments,
    });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyRaid(projectId || ""));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: RaidInput = {
      ...form,
      description: form.description || null,
      owner_name: form.owner_name || null,
      mitigation_plan: form.mitigation_plan || null,
      comments: form.comments || null,
      identified_date: form.identified_date || null,
      target_resolution_date: form.target_resolution_date || null,
      probability: form.probability || null,
    };
    try {
      if (editingId) {
        await updateRaid(session.access_token, editingId, payload);
      } else {
        await createRaid(session.access_token, payload);
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onDelete(raidId: string) {
    if (!session?.access_token) return;
    try {
      await deleteRaid(session.access_token, raidId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-3 xl:grid-cols-6">
        <Input
          placeholder="Search RAID…"
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={raidType}
          onChange={(event) => setRaidType(event.target.value)}
        >
          <option value="">All types</option>
          {RAID_TYPE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          <option value="">All statuses</option>
          {RAID_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={severity}
          onChange={(event) => setSeverity(event.target.value)}
        >
          <option value="">All severity</option>
          {SEVERITY_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <label className="text-muted-foreground flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={criticalOnly}
            onChange={(event) => setCriticalOnly(event.target.checked)}
          />
          Critical open
        </label>
        <label className="text-muted-foreground flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={overdueOnly}
            onChange={(event) => setOverdueOnly(event.target.checked)}
          />
          Overdue
        </label>
      </div>

      <form
        onSubmit={onSubmit}
        className="border-border bg-card space-y-4 rounded-xl border p-4"
      >
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-semibold tracking-tight">
            {editingId ? "Edit RAID item" : "New RAID item"}
          </h3>
          {editingId ? (
            <Button type="button" variant="ghost" size="sm" onClick={resetForm}>
              Cancel edit
            </Button>
          ) : null}
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {!projectId ? (
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="raid-project">Project</Label>
              <select
                id="raid-project"
                required
                className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                value={form.project_id}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    project_id: event.target.value,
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
          <div className="space-y-2">
            <Label htmlFor="raid-type">Type</Label>
            <select
              id="raid-type"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.raid_type}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  raid_type: event.target.value as RaidType,
                }))
              }
            >
              {RAID_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="raid-severity">Severity / impact</Label>
            <select
              id="raid-severity"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.severity}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  severity: event.target.value as Severity,
                }))
              }
            >
              {SEVERITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="raid-title">Title</Label>
            <Input
              id="raid-title"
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
            <Label htmlFor="raid-probability">Probability</Label>
            <select
              id="raid-probability"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.probability ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  probability: (event.target.value ||
                    null) as Probability | null,
                }))
              }
            >
              <option value="">Not set</option>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="raid-status">Status</Label>
            <select
              id="raid-status"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  status: event.target.value as RaidStatus,
                }))
              }
            >
              {RAID_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="raid-owner">Owner</Label>
            <Input
              id="raid-owner"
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
            <Label htmlFor="raid-identified">Identified date</Label>
            <Input
              id="raid-identified"
              type="date"
              value={form.identified_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  identified_date: event.target.value || null,
                }))
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="raid-target">Target resolution date</Label>
            <Input
              id="raid-target"
              type="date"
              value={form.target_resolution_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  target_resolution_date: event.target.value || null,
                }))
              }
            />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="raid-description">Description</Label>
            <textarea
              id="raid-description"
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
            <Label htmlFor="raid-mitigation">Mitigation / action plan</Label>
            <textarea
              id="raid-mitigation"
              className="border-input bg-background min-h-20 w-full rounded-md border px-3 py-2 text-sm"
              value={form.mitigation_plan ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  mitigation_plan: event.target.value,
                }))
              }
            />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="raid-comments">Comments</Label>
            <textarea
              id="raid-comments"
              className="border-input bg-background min-h-16 w-full rounded-md border px-3 py-2 text-sm"
              value={form.comments ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  comments: event.target.value,
                }))
              }
            />
          </div>
        </div>
        <Button type="submit" disabled={saving}>
          {saving
            ? "Saving…"
            : editingId
              ? "Save RAID item"
              : "Create RAID item"}
        </Button>
      </form>

      {loading ? <LoadingState label="Loading RAID…" /> : null}
      {error ? (
        <StatePanel tone="error" title="RAID error" description={error} />
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <StatePanel
          title="No RAID items yet"
          description="Track risks, assumptions, issues, and dependencies. Critical badges apply to open critical risks and issues."
        />
      ) : null}

      {!loading && items.length > 0 ? (
        <div className="border-border overflow-hidden rounded-lg border">
          <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="bg-muted/50 text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">Item</th>
                {!projectId ? (
                  <th className="px-4 py-3 font-medium">Project</th>
                ) : null}
                <th className="px-4 py-3 font-medium">Type</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-border border-t">
                  <td className="px-4 py-3">
                    <div className="font-medium">{item.title}</div>
                    <div className="text-muted-foreground mt-1 flex flex-wrap gap-2 text-xs">
                      <span>{item.severity}</span>
                      {item.is_critical ? (
                        <span className="rounded-full bg-red-100 px-2 py-0.5 font-medium text-red-800">
                          Critical
                        </span>
                      ) : null}
                      {item.is_overdue ? (
                        <span
                          className={cn(
                            "rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-900",
                          )}
                        >
                          Overdue
                        </span>
                      ) : null}
                    </div>
                  </td>
                  {!projectId ? (
                    <td className="px-4 py-3">
                      {projectName(item.project_id)}
                    </td>
                  ) : null}
                  <td className="px-4 py-3">{item.raid_type}</td>
                  <td className="px-4 py-3">{item.status}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => startEdit(item)}
                      >
                        Edit
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => void onDelete(item.id)}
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
