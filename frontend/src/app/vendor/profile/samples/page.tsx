"use client";

import * as React from "react";
import { FileText, Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError } from "@/lib/api/client";
import {
  mediaApi,
  vendorProfileApi,
  type SampleType,
  type VendorSample,
  type VisibilityScope,
} from "@/lib/api/profiles";

export default function VendorSamplesPage() {
  const [items, setItems] = React.useState<VendorSample[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [file, setFile] = React.useState<File | null>(null);
  const [form, setForm] = React.useState({
    title: "",
    description: "",
    sample_type: "HANDWRITTEN" as SampleType,
    language: "English",
    subject: "",
    visibility: "PRIVATE" as VisibilityScope,
  });

  const load = React.useCallback(async () => {
    try {
      setItems(await vendorProfileApi.listSamples());
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      let mediaFileId: string | null = null;
      if (file) {
        const uploaded = await mediaApi.upload(file, "SAMPLE", form.visibility);
        mediaFileId = uploaded.id;
      }
      await vendorProfileApi.createSample({
        title: form.title.trim(),
        description: form.description.trim() || null,
        sample_type: form.sample_type,
        language: form.language.trim() || null,
        subject: form.subject.trim() || null,
        media_file_id: mediaFileId,
        visibility: form.visibility,
      });
      setForm({
        title: "",
        description: "",
        sample_type: "HANDWRITTEN",
        language: "English",
        subject: "",
        visibility: "PRIVATE",
      });
      setFile(null);
      toast.success("Sample uploaded");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to upload sample.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this work sample?")) return;
    try {
      await vendorProfileApi.deleteSample(id);
      toast.success("Sample deleted");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Delete failed.");
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Handwriting & Digital Samples">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Upload Work Sample</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleCreate(e)} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="sp-title">Sample Title *</Label>
              <Input
                id="sp-title"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sp-type">Sample Type</Label>
              <select
                id="sp-type"
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={form.sample_type}
                onChange={(e) => setForm({ ...form, sample_type: e.target.value as SampleType })}
              >
                <option value="HANDWRITTEN">Handwritten</option>
                <option value="DIGITAL">Digital</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sp-lang">Language</Label>
              <Input
                id="sp-lang"
                value={form.language}
                onChange={(e) => setForm({ ...form, language: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sp-subj">Subject</Label>
              <Input
                id="sp-subj"
                placeholder="e.g. Physics"
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="sp-desc">Description</Label>
              <textarea
                id="sp-desc"
                rows={2}
                className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sp-vis">Visibility</Label>
              <select
                id="sp-vis"
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={form.visibility}
                onChange={(e) => setForm({ ...form, visibility: e.target.value as VisibilityScope })}
              >
                <option value="PRIVATE">Private (owner &amp; admin only)</option>
                <option value="PUBLIC">Public (authenticated preview)</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sp-file">Document / Image</Label>
              <Input
                id="sp-file"
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.pdf,.docx,.txt"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" variant="lime" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Add Sample
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {!loading && items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No samples yet"
          description="Upload handwriting or digital work samples for verification review."
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="flex items-start justify-between gap-3 p-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{item.title}</p>
                    <Badge variant="secondary">{item.sample_type}</Badge>
                    <Badge variant="outline">{item.visibility}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {[item.subject, item.language].filter(Boolean).join(" · ") || "General"}
                  </p>
                </div>
                <Button variant="outline" size="icon" onClick={() => void handleDelete(item.id)}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </ProfileShell>
  );
}
