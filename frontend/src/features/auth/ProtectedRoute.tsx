import { Navigate, Outlet, useLocation } from "react-router-dom";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { useAuth } from "@/features/auth/AuthContext";

export function ProtectedRoute() {
  const { status, configured, error } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <div className="mx-auto max-w-3xl px-6 py-16">
        <LoadingState label="Checking your session…" />
      </div>
    );
  }

  if (!configured) {
    return (
      <div className="mx-auto max-w-3xl px-6 py-16">
        <StatePanel
          tone="error"
          title="Supabase Auth is not configured"
          description={
            error ||
            "Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env, then restart Vite."
          }
        />
      </div>
    );
  }

  if (status !== "authenticated") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return <Outlet />;
}
