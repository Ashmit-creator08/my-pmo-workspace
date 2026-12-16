import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/AuthContext";
import { ProjectFormFields } from "@/features/projects/ProjectFormFields";
import { ApiError } from "@/lib/api";
import {
  createProject,
  getProject,
  updateProject,
  type ProjectInput,
} from "@/lib/projects";

const emptyForm: ProjectInput = {
  name: "",
  client: "",
  description: "",
  objectives: "",
  scope: "",
  project_manager: "",
  start_date: null,
  end_date: null,
  status: "planning",
  health: "not_assessed",
  category: "",
  stakeholders: "",
  notes: "",
};

export function ProjectFormPage() {
  const { projectId } = useParams();
  const isEdit = Boolean(projectId);
  const { session } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState<ProjectInput>(emptyForm);
  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isEdit || !projectId || !session?.access_token) return;
    let mounted = true;
    (async () => {
      try {
        const project = await getProject(session.access_token, projectId);
        if (!mounted) return;
        setForm({
          name: project.name,
          client: project.client,
          description: project.description,
          objectives: project.objectives,
          scope: project.scope,
          project_manager: project.project_manager,
          start_date: project.start_date,
          end_date: project.end_date,
          status: project.status,
          health: project.health,
          category: project.category,
          stakeholders: project.stakeholders,
          notes: project.notes,
        });
      } catch (err) {
        if (mounted) {
          setError(
            err instanceof Error ? err.message : "Failed to load project",
          );
        }
      } finally {
        if (mounted) setLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, [isEdit, projectId, session?.access_token]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setError(null);
    const payload: ProjectInput = {
      ...form,
      client: form.client || null,
      description: form.description || null,
      objectives: form.objectives || null,
      scope: form.scope || null,
      project_manager: form.project_manager || null,
      category: form.category || null,
      stakeholders: form.stakeholders || null,
      notes: form.notes || null,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
    };
    try {
      if (isEdit && projectId) {
        const updated = await updateProject(
          session.access_token,
          projectId,
          payload,
        );
        navigate(`/projects/${updated.id}`);
      } else {
        const created = await createProject(session.access_token, payload);
        navigate(`/projects/${created.id}`);
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Save failed",
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <LoadingState label="Loading project…" />;
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">
            {isEdit ? "Edit project" : "New project"}
          </h2>
          <p className="text-muted-foreground mt-1 text-sm">
            Fields match the Phase 2 project master data from the problem
            statement.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link
            to={isEdit && projectId ? `/projects/${projectId}` : "/projects"}
          >
            Cancel
          </Link>
        </Button>
      </div>

      {error ? (
        <StatePanel
          tone="error"
          title="Could not save project"
          description={error}
        />
      ) : null}

      <form
        onSubmit={onSubmit}
        className="border-border bg-card space-y-6 rounded-xl border p-5"
      >
        <ProjectFormFields value={form} onChange={setForm} />
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : isEdit ? "Save changes" : "Create project"}
        </Button>
      </form>
    </div>
  );
}
