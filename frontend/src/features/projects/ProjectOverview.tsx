import { useOutletContext } from "react-router-dom";

import { StatePanel } from "@/components/states/StatePanel";
import type { Project } from "@/lib/projects";

export function ProjectOverview() {
  const { project } = useOutletContext<{ project: Project }>();

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <StatePanel
        title="Description"
        description={project.description || "No description recorded yet."}
      />
      <StatePanel
        title="Objectives"
        description={project.objectives || "No objectives recorded yet."}
      />
      <StatePanel
        title="Scope"
        description={project.scope || "No scope recorded yet."}
      />
      <StatePanel
        title="Stakeholders"
        description={project.stakeholders || "No stakeholders recorded yet."}
      />
      <StatePanel
        title="Schedule"
        description={`Start: ${project.start_date || "Not set"} · End: ${project.end_date || "Not set"}`}
      />
      <StatePanel
        title="Notes"
        description={project.notes || "No notes recorded yet."}
      />
      <StatePanel
        compact
        title="Workspace modules"
        description="Use the tabs above for Tasks & RAID, Process Excellence, PO & Invoices, Reports, Data Upload, Knowledge Hub, and Copilot — all scoped to this project."
        className="lg:col-span-2"
      />
    </div>
  );
}
