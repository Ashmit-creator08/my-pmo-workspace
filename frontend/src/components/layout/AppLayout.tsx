import { useMemo, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import { AppSidebar } from "@/components/layout/AppSidebar";
import { AppTopbar } from "@/components/layout/AppTopbar";
import { mainNavItems } from "@/lib/navigation";

function resolveTitle(pathname: string): string {
  const exact = mainNavItems.find((item) => item.to === pathname);
  if (exact) return exact.label;

  if (pathname === "/projects/new") return "New project";
  if (/^\/projects\/[^/]+\/edit$/.test(pathname)) return "Edit project";
  if (/^\/projects\/[^/]+/.test(pathname)) return "Project workspace";

  return "Workspace";
}

export function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();

  const title = useMemo(
    () => resolveTitle(location.pathname),
    [location.pathname],
  );

  return (
    <div className="bg-background min-h-screen lg:flex">
      <AppSidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppTopbar title={title} onMenuClick={() => setSidebarOpen(true)} />
        <main className="flex-1 px-4 py-5 md:px-6 md:py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
