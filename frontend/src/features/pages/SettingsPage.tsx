import { useEffect, useState, type FormEvent } from "react";

import { PageHeader } from "@/components/layout/PageHeader";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError, updateMySettings } from "@/lib/api";

export function SettingsPage() {
  const { me, session, refreshMe } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [timezone, setTimezone] = useState("UTC");
  const [currency, setCurrency] = useState("USD");
  const [dateFormat, setDateFormat] = useState("YYYY-MM-DD");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!me) return;
    setDisplayName(me.user.display_name || "");
    setTimezone(me.settings.timezone);
    setCurrency(me.settings.currency);
    setDateFormat(me.settings.date_format);
  }, [me]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session?.access_token) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      await updateMySettings(session.access_token, {
        display_name: displayName.trim() || undefined,
        timezone: timezone.trim(),
        currency: currency.trim().toUpperCase(),
        date_format: dateFormat.trim(),
      });
      await refreshMe();
      setMessage("Settings saved.");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError(err instanceof Error ? err.message : "Save failed");
      }
    } finally {
      setSaving(false);
    }
  }

  if (!me) {
    return <LoadingState label="Loading settings…" />;
  }

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-5">
      <PageHeader
        title="Settings"
        description="Profile and workspace preferences for the signed-in owner."
      />

      {!me.database.reachable ? (
        <StatePanel
          tone="error"
          title="Database not connected"
          description={me.database.message}
        />
      ) : null}

      <form
        onSubmit={onSubmit}
        className="border-border bg-card space-y-4 rounded-xl border p-5"
      >
        <div className="space-y-2">
          <Label htmlFor="displayName">Display name</Label>
          <Input
            id="displayName"
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="timezone">Timezone</Label>
          <Input
            id="timezone"
            value={timezone}
            onChange={(event) => setTimezone(event.target.value)}
            placeholder="UTC"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="currency">Currency</Label>
          <Input
            id="currency"
            value={currency}
            maxLength={3}
            onChange={(event) => setCurrency(event.target.value.toUpperCase())}
            placeholder="USD"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="dateFormat">Date format</Label>
          <Input
            id="dateFormat"
            value={dateFormat}
            onChange={(event) => setDateFormat(event.target.value)}
            placeholder="YYYY-MM-DD"
          />
        </div>

        {error ? (
          <p className="text-destructive text-sm" role="alert">
            {error}
          </p>
        ) : null}
        {message ? (
          <p className="text-sm text-emerald-700" role="status">
            {message}
          </p>
        ) : null}

        <Button type="submit" disabled={saving || !me.database.reachable}>
          {saving ? "Saving…" : "Save settings"}
        </Button>
      </form>
    </div>
  );
}
