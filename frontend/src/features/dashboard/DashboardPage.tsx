import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import {
  DataTable,
  dataTableClassName,
  dataTableHeadClassName,
  dataTableTdClassName,
  dataTableThClassName,
} from "@/components/ui/data-table";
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
  getDashboard,
  listProjects,
  type DashboardResponse,
  type Project,
} from "@/lib/projects";
import { cn } from "@/lib/utils";

function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string | number;
  hint?: string;
}) {
  return (
    <div className="border-border bg-card rounded-lg border px-3.5 py-3">
      <p className="text-muted-foreground text-[11px] font-medium tracking-wide uppercase">
        {label}
      </p>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight tabular-nums">
        {value}
      </p>
      {hint ? (
        <p className="text-muted-foreground mt-1 line-clamp-2 text-xs">{hint}</p>
      ) : null}
    </div>
  );
}

export function DashboardPage() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const [projectOptions, setProjectOptions] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [projects, board] = await Promise.all([
        listProjects(session.access_token, {
          include_archived: true,
        }),
        getDashboard(session.access_token, {
          project_id: projectId || undefined,
          include_archived: includeArchived,
        }),
      ]);
      setProjectOptions(projects.items);
      setDashboard(board);
    } catch (err) {
      setDashboard(null);
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load dashboard",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, projectId, includeArchived]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <PageHeader
        title="Dashboard"
        description="Portfolio pulse from live project, task, RAID, commercial, and document records."
        actions={
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Select
              className="min-w-48"
              value={projectId}
              onChange={(event) => setProjectId(event.target.value)}
              aria-label="Filter by project"
            >
              <option value="">All projects</option>
              {projectOptions.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                  {project.archived_at ? " (archived)" : ""}
                </option>
              ))}
            </Select>
            <label className="text-muted-foreground flex items-center gap-2 text-sm whitespace-nowrap">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(event) => setIncludeArchived(event.target.checked)}
              />
              Include archived
            </label>
          </div>
        }
      />

      {loading ? <LoadingState label="Calculating dashboard…" /> : null}

      {error ? (
        <StatePanel
          tone="error"
          title="Dashboard unavailable"
          description={error}
          actionLabel="Retry"
          onAction={() => void load()}
        />
      ) : null}

      {!loading && !error && dashboard && dashboard.projects.total === 0 ? (
        <StatePanel
          title="No project data in this view"
          description={
            projectId
              ? "The selected project is archived or unavailable under the current filters."
              : "Create a project to populate totals, status, and health from actual records."
          }
          actionLabel="Go to projects"
          onAction={() => navigate("/projects")}
        />
      ) : null}

      {!loading && !error && dashboard && dashboard.projects.total > 0 ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Total projects"
              value={dashboard.projects.total}
              hint={
                dashboard.last_updated_at
                  ? `Last update ${new Date(dashboard.last_updated_at).toLocaleString()}`
                  : undefined
              }
            />
            <MetricCard
              label="Active projects"
              value={dashboard.projects.active}
              hint="Status = active and not archived"
            />
            <MetricCard
              label="Open tasks"
              value={dashboard.tasks.available ? dashboard.tasks.open : "—"}
              hint={
                dashboard.tasks.available
                  ? `${dashboard.tasks.overdue} overdue`
                  : dashboard.tasks.message
              }
            />
            <MetricCard
              label="Critical RAID"
              value={
                dashboard.raid.available ? dashboard.raid.critical_open : "—"
              }
              hint={
                dashboard.raid.available
                  ? "Open critical risks and issues"
                  : dashboard.raid.message
              }
            />
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            <div className="border-border bg-card rounded-lg border p-4">
              <h3 className="text-sm font-semibold tracking-tight">
                Status breakdown
              </h3>
              <ul className="mt-3 space-y-2 text-sm">
                {Object.entries(dashboard.projects.by_status).map(
                  ([key, count]) => (
                    <li key={key} className="flex items-center justify-between gap-3">
                      <span
                        className={cn(
                          badgeBaseClass,
                          statusClass(key as Project["status"]),
                        )}
                      >
                        {statusLabel(key as Project["status"])}
                      </span>
                      <span className="font-medium tabular-nums">{count}</span>
                    </li>
                  ),
                )}
              </ul>
            </div>

            <div className="border-border bg-card rounded-lg border p-4">
              <h3 className="text-sm font-semibold tracking-tight">
                Health (RAG)
              </h3>
              <ul className="mt-3 space-y-2 text-sm">
                {Object.entries(dashboard.projects.by_health).map(
                  ([key, count]) => (
                    <li key={key} className="flex items-center justify-between gap-3">
                      <span
                        className={cn(
                          badgeBaseClass,
                          healthClass(key as Project["health"]),
                        )}
                      >
                        {healthLabel(key as Project["health"])}
                      </span>
                      <span className="font-medium tabular-nums">{count}</span>
                    </li>
                  ),
                )}
              </ul>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <StatePanel
              compact
              title="Upcoming milestones"
              description={
                dashboard.milestones.available
                  ? dashboard.milestones.upcoming.length > 0
                    ? dashboard.milestones.upcoming
                        .map((item) => {
                          const row = item as {
                            title?: string;
                            due_date?: string | null;
                          };
                          return `${row.title ?? "Milestone"}${
                            row.due_date ? ` (${row.due_date})` : ""
                          }`;
                        })
                        .join(" · ")
                    : "No upcoming milestones recorded."
                  : dashboard.milestones.message
              }
            />
            <StatePanel
              compact
              title="Process Excellence"
              description={
                dashboard.process?.available
                  ? `${dashboard.process.open_high_impact} open high-impact items`
                  : "Process metrics unavailable."
              }
            />
            <StatePanel
              compact
              title="Recent approved updates"
              description={
                dashboard.updates.available
                  ? `${dashboard.updates.recent_approved.length} recent updates`
                  : dashboard.updates.message
              }
            />
            <StatePanel
              compact
              title="Commercial alerts"
              description={
                dashboard.commercial.available
                  ? [
                      `${dashboard.commercial.pending_items} pending`,
                      `${dashboard.commercial.overdue_items ?? 0} overdue`,
                      ...(dashboard.commercial.by_currency ?? []).map(
                        (row) =>
                          `${row.currency}: outstanding ${row.outstanding_amount ?? "0"}`,
                      ),
                    ].join(" · ")
                  : dashboard.commercial.message
              }
            />
            <StatePanel
              compact
              title="Document alerts"
              description={
                dashboard.documents.available
                  ? [
                      `${dashboard.documents.processing_alerts} processing alerts`,
                      `${dashboard.documents.pending_reviews ?? 0} pending reviews`,
                    ].join(" · ")
                  : dashboard.documents.message
              }
              className="md:col-span-2"
            />
          </div>

          <DataTable
            toolbar={
              <>
                <h3 className="text-sm font-semibold tracking-tight">
                  Projects in view
                </h3>
                <Link
                  to="/projects"
                  className="text-primary text-sm font-medium hover:underline"
                >
                  Manage projects
                </Link>
              </>
            }
          >
            <table className={dataTableClassName}>
              <thead className={dataTableHeadClassName}>
                <tr>
                  <th className={dataTableThClassName}>Name</th>
                  <th className={dataTableThClassName}>Status</th>
                  <th className={dataTableThClassName}>Health</th>
                  <th
                    className={cn(
                      dataTableThClassName,
                      "hidden md:table-cell",
                    )}
                  >
                    Updated
                  </th>
                </tr>
              </thead>
              <tbody>
                {dashboard.project_summaries.map((project) => (
                  <tr key={project.id}>
                    <td className={dataTableTdClassName}>
                      <Link
                        to={`/projects/${project.id}`}
                        className="text-foreground font-medium hover:underline"
                      >
                        {project.name}
                      </Link>
                    </td>
                    <td className={dataTableTdClassName}>
                      <span
                        className={cn(
                          badgeBaseClass,
                          statusClass(project.status),
                        )}
                      >
                        {statusLabel(project.status)}
                      </span>
                    </td>
                    <td className={dataTableTdClassName}>
                      <span
                        className={cn(
                          badgeBaseClass,
                          healthClass(project.health),
                        )}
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
                      {project.updated_at
                        ? new Date(project.updated_at).toLocaleString()
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </DataTable>
        </>
      ) : null}
    </div>
  );
}
