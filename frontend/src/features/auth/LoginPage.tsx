import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";

export function LoginPage() {
  const { status, configured, error, signIn, signUp, clearError } = useAuth();
  const location = useLocation();
  const redirectTo =
    (location.state as { from?: string } | null)?.from || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  if (status === "loading") {
    return (
      <div className="mx-auto flex min-h-screen max-w-md items-center px-6">
        <LoadingState label="Preparing sign-in…" />
      </div>
    );
  }

  if (status === "authenticated") {
    return <Navigate to={redirectTo} replace />;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    setInfo(null);
    clearError();
    setSubmitting(true);
    try {
      if (mode === "signin") {
        await signIn(email.trim(), password);
      } else {
        await signUp(email.trim(), password);
        setInfo(
          "Account created. If email confirmation is enabled in Supabase, confirm your email before signing in.",
        );
        setMode("signin");
      }
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Authentication failed",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden bg-[radial-gradient(circle_at_top_left,#dbe7f5,transparent_42%),radial-gradient(circle_at_bottom_right,#edf2f7,transparent_40%),#f7f9fc]">
      <div className="mx-auto flex min-h-screen w-full max-w-6xl flex-col justify-center gap-10 px-6 py-12 lg:flex-row lg:items-center lg:gap-16">
        <div className="max-w-xl">
          <p className="text-sm font-semibold tracking-[0.2em] text-slate-500 uppercase">
            My PMO Workspace
          </p>
          <h1 className="mt-3 text-4xl font-semibold tracking-tight text-balance text-slate-900 md:text-5xl">
            Sign in to your project operations hub
          </h1>
          <p className="mt-4 max-w-lg text-base text-pretty text-slate-600">
            One authenticated owner managing multiple projects — tasks, RAID,
            commercial tracking, document knowledge, Copilot, and status
            reports in a single personal PMO workspace.
          </p>
        </div>

        <div className="border-border bg-card w-full max-w-md rounded-2xl border p-6 shadow-sm">
          {!configured ? (
            <StatePanel
              tone="error"
              title="Missing Supabase configuration"
              description="Create frontend/.env with VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY (anon key only). Never put the service role key in the frontend."
            />
          ) : (
            <form className="space-y-4" onSubmit={onSubmit}>
              <div>
                <h2 className="text-xl font-semibold tracking-tight">
                  {mode === "signin" ? "Sign in" : "Create account"}
                </h2>
                <p className="text-muted-foreground mt-1 text-sm">
                  Email and password via Supabase Auth.
                </p>
              </div>

              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete={
                    mode === "signin" ? "current-password" : "new-password"
                  }
                  required
                  minLength={6}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
              </div>

              {(localError || error) && (
                <p className="text-destructive text-sm" role="alert">
                  {localError || error}
                </p>
              )}
              {info && (
                <p className="text-sm text-slate-600" role="status">
                  {info}
                </p>
              )}

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting
                  ? "Please wait…"
                  : mode === "signin"
                    ? "Sign in"
                    : "Sign up"}
              </Button>

              <button
                type="button"
                className="text-muted-foreground hover:text-foreground w-full text-center text-sm"
                onClick={() => {
                  setMode((current) =>
                    current === "signin" ? "signup" : "signin",
                  );
                  setLocalError(null);
                  setInfo(null);
                  clearError();
                }}
              >
                {mode === "signin"
                  ? "Need an account? Sign up"
                  : "Already registered? Sign in"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
