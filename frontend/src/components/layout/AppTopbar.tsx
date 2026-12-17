import { Menu, Moon, Sun } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/AuthContext";
import { useTheme } from "@/features/theme/ThemeContext";

type AppTopbarProps = {
  title: string;
  onMenuClick: () => void;
};

export function AppTopbar({ title, onMenuClick }: AppTopbarProps) {
  const { me, user, signOut } = useAuth();
  const { resolved, toggleLightDark } = useTheme();
  const displayName =
    me?.user.display_name || user?.email?.split("@")[0] || "Signed in";

  return (
    <header className="border-border bg-background/95 sticky top-0 z-30 flex items-center justify-between gap-3 border-b px-4 py-2.5 backdrop-blur md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="lg:hidden"
          onClick={onMenuClick}
          aria-label="Open navigation"
        >
          <Menu className="size-4" />
        </Button>
        <div className="min-w-0">
          <p className="text-muted-foreground text-[11px] tracking-wide uppercase">
            My PMO Workspace
          </p>
          <h1 className="truncate text-base font-semibold tracking-tight md:text-lg">
            {title}
          </h1>
        </div>
      </div>
      <div className="flex items-center gap-2 sm:gap-3">
        <div className="hidden min-w-0 text-right sm:block">
          <p className="truncate text-sm font-medium">{displayName}</p>
          <p className="text-muted-foreground truncate text-xs">{user?.email}</p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={toggleLightDark}
          aria-label={
            resolved === "dark" ? "Switch to light theme" : "Switch to dark theme"
          }
          title={resolved === "dark" ? "Light theme" : "Dark theme"}
        >
          {resolved === "dark" ? (
            <Sun className="size-4" />
          ) : (
            <Moon className="size-4" />
          )}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void signOut()}
        >
          Sign out
        </Button>
      </div>
    </header>
  );
}
