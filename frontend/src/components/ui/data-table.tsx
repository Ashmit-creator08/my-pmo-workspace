import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

type DataTableProps = {
  children: ReactNode;
  className?: string;
  toolbar?: ReactNode;
};

/** Scrollable table shell — prevents clipped columns on narrow viewports. */
export function DataTable({ children, className, toolbar }: DataTableProps) {
  return (
    <div
      className={cn(
        "border-border bg-card overflow-hidden rounded-lg border",
        className,
      )}
    >
      {toolbar ? (
        <div className="bg-muted/40 border-border flex items-center justify-between gap-3 border-b px-3 py-2.5">
          {toolbar}
        </div>
      ) : null}
      <div className="overflow-x-auto">{children}</div>
    </div>
  );
}

export const dataTableClassName =
  "w-full min-w-[36rem] text-left text-sm";

export const dataTableHeadClassName =
  "bg-muted/50 text-muted-foreground border-border border-b";

export const dataTableThClassName =
  "px-3 py-2 text-xs font-semibold tracking-wide uppercase whitespace-nowrap";

export const dataTableTdClassName = "border-border border-t px-3 py-2 align-top";
