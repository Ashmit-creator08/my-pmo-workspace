import { useState } from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { RaidPanel } from "@/features/raid/RaidPanel";
import { MilestonesPanel } from "@/features/tasks/MilestonesPanel";
import { TasksPanel } from "@/features/tasks/TasksPanel";
import type { Project } from "@/lib/projects";
import { cn } from "@/lib/utils";

type Tab = "tasks" | "raid" | "milestones";

export function TasksRaidPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const projectId = params.projectId || outlet?.project?.id;
  const [tab, setTab] = useState<Tab>("tasks");

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <PageHeader
        title="Tasks & RAID"
        description={
          projectId
            ? "Project-scoped tasks, RAID, and milestones."
            : "All-project view of tasks and RAID across your portfolio."
        }
      />

      <div className="border-border flex flex-wrap gap-1 border-b">
        {(
          [
            ["tasks", "Tasks"],
            ["raid", "RAID"],
            ...(projectId ? [["milestones", "Milestones"] as const] : []),
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={cn(
              "border-b-2 px-3 py-2 text-sm transition-colors",
              tab === key
                ? "border-primary text-primary font-medium"
                : "text-muted-foreground hover:text-foreground border-transparent",
            )}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "tasks" ? <TasksPanel projectId={projectId} /> : null}
      {tab === "raid" ? <RaidPanel projectId={projectId} /> : null}
      {tab === "milestones" && projectId ? (
        <MilestonesPanel projectId={projectId} />
      ) : null}
    </div>
  );
}
