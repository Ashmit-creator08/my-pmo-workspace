import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import {
  DataTable,
  dataTableClassName,
  dataTableHeadClassName,
  dataTableTdClassName,
  dataTableThClassName,
} from "@/components/ui/data-table";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/features/auth/AuthContext";
import {
  badgeBaseClass,
  healthClass,
  healthLabel,
  statusClass,
  statusLabel,
} from "@/features/projects/projectLabels";
import { ApiError } from "@/lib/api";
import {
  archiveProject,
  listProjects,
  PROJECT_HEALTH_OPTIONS,
  PROJECT_STATUS_OPTIONS,
  unarchiveProject,
  type Project,
} from "@/lib/projects";
import { cn } from "@/lib/utils";

export function ProjectsPage() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const [items, setItems] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [health, setHealth] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const response = await listProjects(session.access_token, {
        q: q.trim() || undefined,
        status: status || undefined,
        health: health || undefined,
        include_archived: includeArchived,
      });
      setItems(response.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load projects",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, q, status, health, includeArchived]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onArchiveToggle(project: Project) {
    if (!session?.access_token) return;
    try {
      if (project.archived_at) {
        await unarchiveProject(session.access_token, project.id);
      } else {
        await archiveProject(session.access_token, project.id);
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Archive action failed");
    }
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <PageHeader
        title="Projects"
        description="Create and manage project workspaces. Filters and health use live database records."
        actions={
          <Button asChild size="sm">
            <Link to="/projects/new">New project</Link>
          </Button>
        }
      />

      <div className="border-border bg-card grid gap-3 rounded-lg border p-3 md:grid-cols-4">
        <Input
          placeholder="Search name, client…"
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
        <Select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          aria-label="Filter by status"
        >
          <option value="">All statuses</option>
          {PROJECT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
        <Select
          value={health}
          onChange={(event) => setHealth(event.target.value)}
          aria-label="Filter by health"
        >
          <option value="">All health</option>
          {PROJECT_HEALTH_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
        <label className="text-muted-foreground flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(event) => setIncludeArchived(event.target.checked)}
          />
          Include archived
        </label>
      </div>

      {loading ? <LoadingState label="Loading projects…" /> : null}

      {error ? (
        <StatePanel
          tone="error"
          title="Could not load projects"
          description={error}
          actionLabel="Retry"
          onAction={() => void load()}
        />
      ) : null}

      {!loading && !error && items.length === 0 ? (
        <StatePanel
          title="No projects yet"
          description="Create your first project to open a workspace and feed the dashboard from real records."
          actionLabel="Create project"
          onAction={() => navigate("/projects/new")}
        />
      ) : null}

      {!loading && !error && items.length > 0 ? (
        <DataTable>
          <table className={dataTableClassName}>
            <thead className={dataTableHeadClassName}>
              <tr>
                <th className={dataTableThClassName}>Project</th>
                <th className={dataTableThClassName}>Status</th>
                <th className={dataTableThClassName}>Health</th>
                <th
                  className={cn(dataTableThClassName, "hidden md:table-cell")}
                >
                  Client
                </th>
                <th className={dataTableThClassName}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((project) => (
                <tr key={project.id}>
                  <td className={cn(dataTableTdClassName, "min-w-40")}>
                    <Link
                      to={`/projects/${project.id}`}
                      className="font-medium hover:underline"
                    >
                      {project.name}
                    </Link>
                    {project.archived_at ? (
                      <span className="text-muted-foreground ml-2 text-xs">
                        Archived
                      </span>
                    ) : null}
                  </td>
                  <td className={dataTableTdClassName}>
                    <span
                      className={cn(badgeBaseClass, statusClass(project.status))}
                    >
                      {statusLabel(project.status)}
                    </span>
                  </td>
                  <td className={dataTableTdClassName}>
                    <span
                      className={cn(badgeBaseClass, healthClass(project.health))}
                    >
                      {healthLabel(project.health)}
                    </span>
                  </td>
                  <td
                    className={cn(
                      dataTableTdClassName,
                      "text-muted-foreground hidden md:table-cell",
                    )}
                  >
                    {project.client || "—"}
                  </td>
                  <td className={dataTableTdClassName}>
                    <div className="flex flex-wrap gap-1.5">
                      <Button asChild size="sm" variant="outline">
                        <Link to={`/projects/${project.id}/edit`}>Edit</Link>
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => void onArchiveToggle(project)}
                      >
                        {project.archived_at ? "Restore" : "Archive"}
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </DataTable>
      ) : null}
    </div>
  );
}
