import { useCallback, useEffect, useState, type FormEvent } from "react";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import { listProjects, type Project } from "@/lib/projects";
import {
  createTask,
  deleteTask,
  listTasks,
  TASK_PRIORITY_OPTIONS,
  TASK_STATUS_OPTIONS,
  updateTask,
  type Task,
  type TaskInput,
  type TaskPriority,
  type TaskStatus,
} from "@/lib/tasksRaid";
import { cn } from "@/lib/utils";

type TasksPanelProps = {
  projectId?: string;
};

const emptyTask = (projectId = ""): TaskInput => ({
  project_id: projectId,
  title: "",
  description: "",
  owner_name: "",
  priority: "medium",
  status: "todo",
  start_date: null,
  due_date: null,
  completion_date: null,
  notes: "",
});

export function TasksPanel({ projectId }: TasksPanelProps) {
  const { session } = useAuth();
  const [projects, setProjects] = useState<Project[]>([]);
  const [items, setItems] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [form, setForm] = useState<TaskInput>(emptyTask(projectId || ""));
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [taskResult, projectResult] = await Promise.all([
        listTasks(session.access_token, {
          project_id: projectId,
          q: q.trim() || undefined,
          status: status || undefined,
          priority: priority || undefined,
          overdue: overdueOnly || undefined,
        }),
        projectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: true }),
      ]);
      setItems(taskResult.items);
      if (!projectId) setProjects(projectResult.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load tasks",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, projectId, q, status, priority, overdueOnly]);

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

  function startEdit(task: Task) {
    setEditingId(task.id);
    setForm({
      project_id: task.project_id,
      title: task.title,
      description: task.description,
      owner_name: task.owner_name,
      priority: task.priority,
      status: task.status,
      start_date: task.start_date,
      due_date: task.due_date,
      completion_date: task.completion_date,
      notes: task.notes,
    });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyTask(projectId || ""));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: TaskInput = {
      ...form,
      description: form.description || null,
      owner_name: form.owner_name || null,
      notes: form.notes || null,
      start_date: form.start_date || null,
      due_date: form.due_date || null,
      completion_date: form.completion_date || null,
    };
    try {
      if (editingId) {
        await updateTask(session.access_token, editingId, payload);
      } else {
        await createTask(session.access_token, payload);
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function onDelete(taskId: string) {
    if (!session?.access_token) return;
    try {
      await deleteTask(session.access_token, taskId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-4">
        <Input
          placeholder="Search tasks…"
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
        <select
          className="border-input bg-background h-10 rounded-md border px-3 text-sm"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          <option value="">All statuses</option>
          {TASK_STATUS_OPTIONS.map((option) => (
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
          {TASK_PRIORITY_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <label className="text-muted-foreground flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={overdueOnly}
            onChange={(event) => setOverdueOnly(event.target.checked)}
          />
          Overdue only
        </label>
      </div>

      <form
        onSubmit={onSubmit}
        className="border-border bg-card space-y-4 rounded-xl border p-4"
      >
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-semibold tracking-tight">
            {editingId ? "Edit task" : "New task"}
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
              <Label htmlFor="task-project">Project</Label>
              <select
                id="task-project"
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
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="task-title">Title</Label>
            <Input
              id="task-title"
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
            <Label htmlFor="task-owner">Owner</Label>
            <Input
              id="task-owner"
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
            <Label htmlFor="task-priority">Priority</Label>
            <select
              id="task-priority"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.priority}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  priority: event.target.value as TaskPriority,
                }))
              }
            >
              {TASK_PRIORITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="task-status">Status</Label>
            <select
              id="task-status"
              className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
              value={form.status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  status: event.target.value as TaskStatus,
                }))
              }
            >
              {TASK_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="task-start">Start date</Label>
            <Input
              id="task-start"
              type="date"
              value={form.start_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  start_date: event.target.value || null,
                }))
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="task-due">Due date</Label>
            <Input
              id="task-due"
              type="date"
              value={form.due_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  due_date: event.target.value || null,
                }))
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="task-done">Completion date</Label>
            <Input
              id="task-done"
              type="date"
              value={form.completion_date ?? ""}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  completion_date: event.target.value || null,
                }))
              }
            />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="task-description">Description</Label>
            <textarea
              id="task-description"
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
            <Label htmlFor="task-notes">Notes</Label>
            <textarea
              id="task-notes"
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
          {saving ? "Saving…" : editingId ? "Save task" : "Create task"}
        </Button>
      </form>

      {loading ? <LoadingState label="Loading tasks…" /> : null}
      {error ? (
        <StatePanel tone="error" title="Tasks error" description={error} />
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <StatePanel
          title="No tasks yet"
          description="Create a task to track work. Overdue badges appear when due date is before today and status is still open."
        />
      ) : null}

      {!loading && items.length > 0 ? (
        <div className="border-border overflow-hidden rounded-lg border">
          <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="bg-muted/50 text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">Task</th>
                {!projectId ? (
                  <th className="px-4 py-3 font-medium">Project</th>
                ) : null}
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Due</th>
                <th className="px-4 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((task) => (
                <tr key={task.id} className="border-border border-t">
                  <td className="px-4 py-3">
                    <div className="font-medium">{task.title}</div>
                    <div className="text-muted-foreground mt-1 text-xs">
                      {task.owner_name || "Unassigned"} · {task.priority}
                      {task.is_overdue ? (
                        <span
                          className={cn(
                            "ml-2 rounded-full bg-red-100 px-2 py-0.5 font-medium text-red-800",
                          )}
                        >
                          Overdue
                        </span>
                      ) : null}
                    </div>
                  </td>
                  {!projectId ? (
                    <td className="px-4 py-3">
                      {projectName(task.project_id)}
                    </td>
                  ) : null}
                  <td className="px-4 py-3">{task.status}</td>
                  <td className="px-4 py-3">{task.due_date || "—"}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => startEdit(task)}
                      >
                        Edit
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => void onDelete(task.id)}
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
