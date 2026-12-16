import { cn } from "@/lib/utils";

type BadgeTone = "neutral" | "info" | "success" | "warning" | "danger";

const toneClass: Record<BadgeTone, string> = {
  neutral: "bg-slate-100 text-slate-700",
  info: "bg-sky-100 text-sky-900",
  success: "bg-emerald-100 text-emerald-800",
  warning: "bg-amber-100 text-amber-900",
  danger: "bg-red-100 text-red-800",
};

type StatusBadgeProps = {
  label: string;
  tone?: BadgeTone;
  className?: string;
  title?: string;
};

export function StatusBadge({
  label,
  tone = "neutral",
  className,
  title,
}: StatusBadgeProps) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex max-w-full items-center truncate rounded px-2 py-0.5 text-xs font-medium",
        toneClass[tone],
        className,
      )}
    >
      {label}
    </span>
  );
}

export function indexingBadgeTone(
  status: string | null | undefined,
): BadgeTone {
  switch (status) {
    case "indexed":
      return "success";
    case "indexing":
      return "warning";
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}

export function indexingBadgeLabel(status: string | null | undefined): string {
  switch (status) {
    case "indexed":
      return "Indexed";
    case "indexing":
      return "Indexing…";
    case "failed":
      return "Index failed";
    case "not_started":
    case undefined:
    case null:
    case "":
      return "Not indexed";
    default:
      return status;
  }
}

export function IndexingStatusBadge({
  status,
  chunkCount,
}: {
  status: string | null | undefined;
  chunkCount?: number | null;
}) {
  const label =
    typeof chunkCount === "number" && status === "indexed"
      ? `${indexingBadgeLabel(status)} · ${chunkCount} chunks`
      : indexingBadgeLabel(status);
  return (
    <StatusBadge
      label={label}
      tone={indexingBadgeTone(status)}
      title={status || "not_started"}
    />
  );
}
