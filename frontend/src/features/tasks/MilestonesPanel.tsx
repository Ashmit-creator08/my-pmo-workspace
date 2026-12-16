import { useCallback, useEffect, useState, type FormEvent } from "react";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import {
  createMilestone,
  deleteMilestone,
  listMilestones,
  updateMilestone,
  type Milestone,
  type MilestoneInput,
  type MilestoneStatus,
} from "@/lib/tasksRaid";

type MilestonesPanelProps = {
  projectId: string;
};

export function MilestonesPanel({ projectId }: MilestonesPanelProps) {
  const { session } = useAuth();
  const [items, setItems] = useState<Milestone[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<MilestoneInput>({
    project_id: projectId,
    title: "",
    due_date: null,
    status: "upcoming",
    notes: "",
  });
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const result = await listMilestones(session.access_token, {
        project_id: projectId,
      });
      setItems(result.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load milestones",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: MilestoneInput = {
      ...form,
      project_id: projectId,
      due_date: form.due_date || null,
      notes: form.notes || null,
    };
    try {
      if (editingId) {
        await updateMilestone(session.access_token, editingId, payload);
      } else {
        await createMilestone(session.access_token, payload);
      }
      setEditingId(null);
      setForm({
        project_id: projectId,
        title: "",
        due_date: null,
        status: "upcoming",
        notes: "",
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={onSubmit}
        className="border-border bg-card grid gap-3 rounded-xl border p-4 md:grid-cols-4"
      >
        <div className="space-y-2 md:col-span-2">
          <Label htmlFor="milestone-title">Milestone</Label>
          <Input
            id="milestone-title"
            required
            value={form.title}
            onChange={(event) =>
              setForm((current) => ({ ...current, title: event.target.value }))
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="milestone-due">Due date</Label>
          <Input
            id="milestone-due"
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
          <Label htmlFor="milestone-status">Status</Label>
          <select
            id="milestone-status"
            className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
            value={form.status}
            onChange={(event) =>
              setForm((current) => ({
                ...current,
                status: event.target.value as MilestoneStatus,
              }))
            }
          >
            <option value="upcoming">Upcoming</option>
            <option value="completed">Completed</option>
            <option value="missed">Missed</option>
          </select>
        </div>
        <div className="md:col-span-4">
          <Button type="submit" disabled={saving}>
            {saving
              ? "Saving…"
              : editingId
                ? "Save milestone"
                : "Add milestone"}
          </Button>
        </div>
      </form>

      {loading ? <LoadingState label="Loading milestones…" /> : null}
      {error ? (
        <StatePanel tone="error" title="Milestones error" description={error} />
      ) : null}
      {!loading && items.length === 0 ? (
        <StatePanel
          title="No milestones"
          description="Add milestones to surface upcoming dates on the dashboard."
        />
      ) : null}
      {!loading && items.length > 0 ? (
        <ul className="border-border divide-border divide-y rounded-xl border">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
            >
              <div>
                <p className="font-medium">{item.title}</p>
                <p className="text-muted-foreground text-xs">
                  {item.due_date || "No date"} · {item.status}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setEditingId(item.id);
                    setForm({
                      project_id: projectId,
                      title: item.title,
                      due_date: item.due_date,
                      status: item.status,
                      notes: item.notes,
                    });
                  }}
                >
                  Edit
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    if (!session?.access_token) return;
                    void deleteMilestone(session.access_token, item.id).then(
                      () => load(),
                    );
                  }}
                >
                  Delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
