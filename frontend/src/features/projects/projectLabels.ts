import type { ProjectHealth, ProjectStatus } from "@/lib/projects";

export function statusLabel(status: ProjectStatus): string {
  switch (status) {
    case "planning":
      return "Planning";
    case "active":
      return "Active";
    case "on_hold":
      return "On hold";
    case "completed":
      return "Completed";
    case "cancelled":
      return "Cancelled";
  }
}

export function healthLabel(health: ProjectHealth): string {
  switch (health) {
    case "red":
      return "Red";
    case "amber":
      return "Amber";
    case "green":
      return "Green";
    case "not_assessed":
      return "Not assessed";
  }
}

/** Traffic-light health for RAG / portfolio signals. */
export function healthClass(health: ProjectHealth): string {
  switch (health) {
    case "red":
      return "bg-red-100 text-red-800";
    case "amber":
      return "bg-amber-100 text-amber-900";
    case "green":
      return "bg-emerald-100 text-emerald-800";
    case "not_assessed":
      return "bg-slate-100 text-slate-700";
  }
}

export function statusClass(status: ProjectStatus): string {
  switch (status) {
    case "active":
      return "bg-sky-100 text-sky-900";
    case "planning":
      return "bg-slate-100 text-slate-800";
    case "on_hold":
      return "bg-amber-100 text-amber-900";
    case "completed":
      return "bg-emerald-100 text-emerald-900";
    case "cancelled":
      return "bg-slate-200 text-slate-700";
  }
}

export const badgeBaseClass =
  "inline-flex max-w-full items-center truncate rounded px-2 py-0.5 text-xs font-medium";
