"use client";

import * as React from "react";
import Link from "next/link";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fetchAdminSettings, upsertAdminSetting, type PlatformSetting } from "@/lib/api/admin-ops";

const DEFAULT_KEYS = [
  { key: "maintenance_mode", label: "Maintenance Mode", placeholder: '{"enabled": false, "message": ""}' },
  { key: "notifications_config", label: "Notifications Config", placeholder: '{"email_enabled": true}' },
  { key: "feature_flags", label: "Feature Flags", placeholder: '{"indore_only": true}' },
  { key: "support_contact", label: "Support Contact", placeholder: '{"email": "support@example.com"}' },
];

export default function AdminSettingsPage() {
  const [settings, setSettings] = React.useState<PlatformSetting[]>([]);
  const [drafts, setDrafts] = React.useState<Record<string, string>>({});
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    try {
      setError(null);
      const rows = await fetchAdminSettings();
      setSettings(rows);
      const map: Record<string, string> = {};
      for (const r of rows) {
        map[r.key] = JSON.stringify(r.value_json);
      }
      setDrafts((prev) => ({ ...prev, ...map }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings.");
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleSave(key: string) {
    try {
      setError(null);
      setNotice(null);
      const raw = drafts[key] ?? "{}";
      const parsed = JSON.parse(raw) as Record<string, unknown>;
      await upsertAdminSetting(key, parsed, `Updated ${key} via Admin Control Center`);
      setNotice(`Saved "${key}".`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid JSON or failed to save setting.");
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Platform Settings">
      {error ? (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <Button asChild variant="outline">
          <Link href="/admin/pricing">Commission &amp; Pricing Policies</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/payments">Manual Payment Instructions</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/service-areas">Indore Service Areas</Link>
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Operational Configuration (Non-Secret)</CardTitle>
          <CardDescription>
            Secrets, credentials, and environment variables are never exposed or editable here.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {DEFAULT_KEYS.map((item) => {
            const current = settings.find((s) => s.key === item.key);
            return (
              <div key={item.key} className="space-y-1.5 rounded-lg border p-3">
                <div className="flex items-center justify-between gap-2">
                  <Label htmlFor={`setting-${item.key}`}>{item.label} ({item.key})</Label>
                  {current ? (
                    <span className="text-[11px] text-muted-foreground">
                      Updated {new Date(current.updated_at).toLocaleString()}
                    </span>
                  ) : null}
                </div>
                <div className="flex gap-2">
                  <Input
                    id={`setting-${item.key}`}
                    className="font-mono text-xs"
                    value={drafts[item.key] ?? ""}
                    placeholder={item.placeholder}
                    onChange={(e) => setDrafts((p) => ({ ...p, [item.key]: e.target.value }))}
                  />
                  <Button size="sm" onClick={() => void handleSave(item.key)}>
                    Save
                  </Button>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
