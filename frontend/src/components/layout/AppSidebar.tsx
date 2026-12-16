import { NavLink } from "react-router-dom";
import { X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { mainNavItems } from "@/lib/navigation";
import { cn } from "@/lib/utils";

type AppSidebarProps = {
  open: boolean;
  onClose: () => void;
};

export function AppSidebar({ open, onClose }: AppSidebarProps) {
  return (
    <>
      <button
        type="button"
        aria-label="Close navigation overlay"
        className={cn(
          "fixed inset-0 z-40 bg-slate-900/40 transition-opacity lg:hidden",
          open ? "opacity-100" : "pointer-events-none opacity-0",
        )}
        onClick={onClose}
      />
      <aside
        className={cn(
          "border-border bg-card fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r transition-transform lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex items-center justify-between px-4 py-3.5">
          <div className="min-w-0">
            <p className="text-muted-foreground text-[11px] font-semibold tracking-[0.16em] uppercase">
              My PMO
            </p>
            <p className="text-foreground truncate text-base font-semibold tracking-tight">
              Workspace
            </p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="lg:hidden"
            onClick={onClose}
            aria-label="Close sidebar"
          >
            <X className="size-4" />
          </Button>
        </div>
        <Separator />
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 py-3">
          {mainNavItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={item.description}
                onClick={onClose}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm transition-colors",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-foreground/85 hover:bg-accent hover:text-accent-foreground",
                  )
                }
              >
                <Icon className="size-4 shrink-0 opacity-90" />
                <span className="truncate font-medium">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
        <div className="border-border text-muted-foreground border-t px-4 py-3 text-xs">
          Personal PMO operations hub
        </div>
      </aside>
    </>
  );
}
