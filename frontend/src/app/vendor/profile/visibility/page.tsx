"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { writersApi, type VendorVisibilitySettings } from "@/lib/api/writers";

const SECTION_LABELS: { key: string; label: string }[] = [
  { key: "about", label: "About / Biography" },
  { key: "education", label: "Education" },
  { key: "experience", label: "Experience" },
  { key: "subjects", label: "Subject Expertise" },
  { key: "languages", label: "Languages" },
  { key: "work_preferences", label: "Work Preferences" },
  { key: "portfolio", label: "Public Portfolio" },
  { key: "samples", label: "Handwriting & Digital Samples" },
  { key: "availability", label: "Availability" },
];

export default function VendorVisibilityPage() {
  const [settings, setSettings] = React.useState<VendorVisibilitySettings | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    writersApi
      .getVisibility()
      .then(setSettings)
      .catch(() => {
        toast.error("Create your vendor profile first to manage visibility.");
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    try {
      const updated = await writersApi.updateVisibility({
        is_publicly_visible: settings.is_publicly_visible,
        public_sections: settings.public_sections,
        portfolio_visibility: settings.portfolio_items.map((p) => ({
          id: p.id,
          visibility: p.visibility,
        })),
        sample_visibility: settings.samples.map((s) => ({
          id: s.id,
          visibility: s.visibility,
        })),
      });
      setSettings(updated);
      toast.success("Marketplace visibility settings saved");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to save visibility settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Marketplace Visibility Settings">
      {loading ? (
        <Skeleton className="h-80 w-full" />
      ) : settings ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Public Profile Discovery</CardTitle>
              <CardDescription>
                Disabling public visibility immediately removes your profile from /writers. Your
                verification status can never be changed here.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <label className="flex items-center gap-3 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={settings.is_publicly_visible}
                  onChange={(e) =>
                    setSettings({ ...settings, is_publicly_visible: e.target.checked })
                  }
                />
                Show my profile in the public writer marketplace
                <Badge variant={settings.is_publicly_visible ? "success" : "warning"}>
                  {settings.is_publicly_visible ? "Public" : "Hidden"}
                </Badge>
              </label>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Visible Profile Sections</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {SECTION_LABELS.map((sec) => (
                <label
                  key={sec.key}
                  className="flex items-center gap-2 rounded-md border border-border px-3 py-2 text-xs"
                >
                  <input
                    type="checkbox"
                    checked={settings.public_sections[sec.key] !== false}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        public_sections: {
                          ...settings.public_sections,
                          [sec.key]: e.target.checked,
                        },
                      })
                    }
                  />
                  {sec.label}
                </label>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Portfolio Item Visibility</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {settings.portfolio_items.length ? (
                settings.portfolio_items.map((item, idx) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-3 rounded-md border border-border px-3 py-2 text-sm"
                  >
                    <span>{item.title}</span>
                    <select
                      className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                      value={item.visibility}
                      onChange={(e) => {
                        const next = [...settings.portfolio_items];
                        next[idx] = { ...item, visibility: e.target.value as "PRIVATE" | "PUBLIC" };
                        setSettings({ ...settings, portfolio_items: next });
                      }}
                    >
                      <option value="PRIVATE">Private</option>
                      <option value="PUBLIC">Public</option>
                    </select>
                  </div>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No portfolio items yet.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Work Sample Visibility</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {settings.samples.length ? (
                settings.samples.map((sample, idx) => (
                  <div
                    key={sample.id}
                    className="flex items-center justify-between gap-3 rounded-md border border-border px-3 py-2 text-sm"
                  >
                    <span>
                      {sample.title}{" "}
                      <span className="text-xs text-muted-foreground">({sample.sample_type})</span>
                    </span>
                    <select
                      className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                      value={sample.visibility}
                      onChange={(e) => {
                        const next = [...settings.samples];
                        next[idx] = {
                          ...sample,
                          visibility: e.target.value as "PRIVATE" | "PUBLIC",
                        };
                        setSettings({ ...settings, samples: next });
                      }}
                    >
                      <option value="PRIVATE">Private</option>
                      <option value="PUBLIC">Public</option>
                    </select>
                  </div>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No work samples yet.</p>
              )}
            </CardContent>
          </Card>

          <div className="flex justify-end">
            <Button variant="lime" disabled={saving} onClick={() => void handleSave()}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Save Visibility Settings
            </Button>
          </div>
        </div>
      ) : null}
    </ProfileShell>
  );
}
