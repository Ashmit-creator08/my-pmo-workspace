import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate, useParams } from "react-router-dom";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/AuthContext";
import {
  badgeBaseClass,
  healthClass,
  healthLabel,
  statusClass,
  statusLabel,
} from "@/features/projects/projectLabels";
import { getProject, type Project } from "@/lib/projects";
import { cn } from "@/lib/utils";

const workspaceLinks = [
  { to: ".", end: true, label: "Overview" },
  { to: "tasks-raid", label: "Tasks & RAID" },
  { to: "process-excellence", label: "Process Excellence" },
  { to: "po-invoices", label: "PO & Invoices" },
  { to: "reports", label: "Reports" },
  { to: "data-upload", label: "Data Upload" },
  { to: "knowledge-hub", label: "Knowledge Hub" },
  { to: "copilot", label: "Copilot" },
];

export function ProjectWorkspace() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { session } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!projectId || !session?.access_token) return;
    let mounted = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const result = await getProject(session.access_token, projectId);
        if (mounted) setProject(result);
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
  }, [projectId, session?.access_token]);

  if (loading) {
    return <LoadingState label="Opening project workspace…" />;
  }

  if (error || !project) {
    return (
      <StatePanel
        tone="error"
        title="Project unavailable"
        description={error || "Project not found"}
        actionLabel="Back to projects"
        onAction={() => navigate("/projects")}
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div className="border-border flex flex-col gap-4 border-b pb-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <Link
            to="/projects"
            className="text-muted-foreground text-sm hover:underline"
          >
            ← All projects
          </Link>
          <h2 className="text-2xl font-semibold tracking-tight">
            {project.name}
          </h2>
          <p className="text-muted-foreground text-sm">
            {project.client || "No client set"}
            {project.project_manager ? ` · PM: ${project.project_manager}` : ""}
          </p>
          <div className="flex flex-wrap gap-2">
            <span className={cn(badgeBaseClass, statusClass(project.status))}>
              {statusLabel(project.status)}
            </span>
            <span className={cn(badgeBaseClass, healthClass(project.health))}>
              {healthLabel(project.health)}
            </span>
            {project.archived_at ? (
              <span className={cn(badgeBaseClass, "bg-slate-200 text-slate-700")}>
                Archived
              </span>
            ) : null}
          </div>
        </div>
        <Button asChild variant="outline" size="sm">
          <Link to={`/projects/${project.id}/edit`}>Edit project</Link>
        </Button>
      </div>

      <nav className="border-border -mx-1 flex gap-1 overflow-x-auto border-b pb-px">
        {workspaceLinks.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.end}
            className={({ isActive }) =>
              cn(
                "border-b-2 px-3 py-2 text-sm whitespace-nowrap transition-colors",
                isActive
                  ? "border-primary text-primary font-medium"
                  : "text-muted-foreground hover:text-foreground border-transparent",
              )
            }
          >
            {link.label}
          </NavLink>
        ))}
      </nav>

      <Outlet context={{ project }} />
    </div>
  );
}
