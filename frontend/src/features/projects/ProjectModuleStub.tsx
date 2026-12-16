import { useOutletContext } from "react-router-dom";

import { StatePanel } from "@/components/states/StatePanel";
import type { Project } from "@/lib/projects";

type ProjectModuleStubProps = {
  title: string;
  phaseHint: string;
};

export function ProjectModuleStub({
  title,
  phaseHint,
}: ProjectModuleStubProps) {
  const { project } = useOutletContext<{ project: Project }>();

  return (
    <StatePanel
      title={`${title} · ${project.name}`}
      description={`${phaseHint} Records for this area will be stored with project_id=${project.id} so they remain project-specific.`}
    />
  );
}
