import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type StatePanelProps = {
  title: string;
  description: string;
  tone?: "neutral" | "error" | "info";
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
  children?: ReactNode;
  compact?: boolean;
};

export function StatePanel({
  title,
  description,
  tone = "neutral",
  actionLabel,
  onAction,
  className,
  children,
  compact = false,
}: StatePanelProps) {
  return (
    <div
      className={cn(
        "border-border bg-card flex flex-col gap-2 rounded-lg border",
        compact ? "px-4 py-4" : "px-4 py-5",
        tone === "error" && "border-destructive/35 bg-destructive/5",
        tone === "info" && "border-sky-200 bg-sky-50/60",
        className,
      )}
    >
      <h3 className="text-base font-semibold tracking-tight">{title}</h3>
      <p className="text-muted-foreground max-w-2xl text-sm text-pretty">
        {description}
      </p>
      {children}
      {actionLabel && onAction ? (
        <div className="pt-1">
          <Button type="button" variant="outline" size="sm" onClick={onAction}>
            {actionLabel}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div
      className="text-muted-foreground flex items-center gap-3 py-8 text-sm"
      role="status"
      aria-live="polite"
    >
      <span className="border-primary/25 border-t-primary inline-block size-4 animate-spin rounded-full border-2" />
      {label}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <StatePanel
      title={title}
      description={description}
      actionLabel={actionLabel}
      onAction={onAction}
      compact
    />
  );
}
