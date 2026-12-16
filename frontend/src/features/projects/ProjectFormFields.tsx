import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  PROJECT_HEALTH_OPTIONS,
  PROJECT_STATUS_OPTIONS,
  type ProjectHealth,
  type ProjectInput,
  type ProjectStatus,
} from "@/lib/projects";

type ProjectFormFieldsProps = {
  value: ProjectInput;
  onChange: (next: ProjectInput) => void;
};

export function ProjectFormFields({ value, onChange }: ProjectFormFieldsProps) {
  function update<K extends keyof ProjectInput>(key: K, next: ProjectInput[K]) {
    onChange({ ...value, [key]: next });
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="name">Project name</Label>
        <Input
          id="name"
          required
          value={value.name}
          onChange={(event) => update("name", event.target.value)}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="client">Client</Label>
        <Input
          id="client"
          value={value.client ?? ""}
          onChange={(event) => update("client", event.target.value)}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="project_manager">Project manager / contact</Label>
        <Input
          id="project_manager"
          value={value.project_manager ?? ""}
          onChange={(event) => update("project_manager", event.target.value)}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="status">Status</Label>
        <select
          id="status"
          className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
          value={value.status ?? "planning"}
          onChange={(event) =>
            update("status", event.target.value as ProjectStatus)
          }
        >
          {PROJECT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-2">
        <Label htmlFor="health">Health</Label>
        <select
          id="health"
          className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
          value={value.health ?? "not_assessed"}
          onChange={(event) =>
            update("health", event.target.value as ProjectHealth)
          }
        >
          {PROJECT_HEALTH_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-2">
        <Label htmlFor="category">Category</Label>
        <Input
          id="category"
          value={value.category ?? ""}
          onChange={(event) => update("category", event.target.value)}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="start_date">Start date</Label>
        <Input
          id="start_date"
          type="date"
          value={value.start_date ?? ""}
          onChange={(event) => update("start_date", event.target.value || null)}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="end_date">End date</Label>
        <Input
          id="end_date"
          type="date"
          value={value.end_date ?? ""}
          onChange={(event) => update("end_date", event.target.value || null)}
        />
      </div>

      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="description">Description</Label>
        <textarea
          id="description"
          className="border-input bg-background min-h-24 w-full rounded-md border px-3 py-2 text-sm"
          value={value.description ?? ""}
          onChange={(event) => update("description", event.target.value)}
        />
      </div>

      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="objectives">Objectives</Label>
        <textarea
          id="objectives"
          className="border-input bg-background min-h-24 w-full rounded-md border px-3 py-2 text-sm"
          value={value.objectives ?? ""}
          onChange={(event) => update("objectives", event.target.value)}
        />
      </div>

      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="scope">Scope</Label>
        <textarea
          id="scope"
          className="border-input bg-background min-h-24 w-full rounded-md border px-3 py-2 text-sm"
          value={value.scope ?? ""}
          onChange={(event) => update("scope", event.target.value)}
        />
      </div>

      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="stakeholders">Stakeholders</Label>
        <textarea
          id="stakeholders"
          className="border-input bg-background min-h-20 w-full rounded-md border px-3 py-2 text-sm"
          value={value.stakeholders ?? ""}
          onChange={(event) => update("stakeholders", event.target.value)}
        />
      </div>

      <div className="space-y-2 md:col-span-2">
        <Label htmlFor="notes">Notes</Label>
        <textarea
          id="notes"
          className="border-input bg-background min-h-20 w-full rounded-md border px-3 py-2 text-sm"
          value={value.notes ?? ""}
          onChange={(event) => update("notes", event.target.value)}
        />
      </div>
    </div>
  );
}
