"use client";

import * as React from "react";
import { Briefcase, Loader2, Trash2 } from "lucide-react";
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
  type VendorPortfolioItem,
  type VisibilityScope,
} from "@/lib/api/profiles";

export default function VendorPortfolioPage() {
  const [items, setItems] = React.useState<VendorPortfolioItem[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [file, setFile] = React.useState<File | null>(null);
  const [form, setForm] = React.useState({
    title: "",
    category: "",
    description: "",
    visibility: "PRIVATE" as VisibilityScope,
  });

  const load = React.useCallback(async () => {
    try {
      setItems(await vendorProfileApi.listPortfolio());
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
        const uploaded = await mediaApi.upload(file, "PORTFOLIO", form.visibility);
        mediaFileId = uploaded.id;
      }
      await vendorProfileApi.createPortfolio({
        title: form.title.trim(),
        category: form.category.trim() || null,
        description: form.description.trim() || null,
        media_file_id: mediaFileId,
        visibility: form.visibility,
      });
      setForm({ title: "", category: "", description: "", visibility: "PRIVATE" });
      setFile(null);
      toast.success("Portfolio item added");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to add portfolio item.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this portfolio item?")) return;
    try {
      await vendorProfileApi.deletePortfolio(id);
      toast.success("Portfolio item deleted");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Delete failed.");
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Portfolio">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Add Portfolio Item</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleCreate(e)} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="pf-title">Title *</Label>
              <Input
                id="pf-title"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pf-cat">Category</Label>
              <Input
                id="pf-cat"
                placeholder="e.g. Research Paper / Diagram"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="pf-desc">Description</Label>
              <textarea
                id="pf-desc"
                rows={3}
                className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pf-vis">Visibility</Label>
              <select
                id="pf-vis"
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={form.visibility}
                onChange={(e) => setForm({ ...form, visibility: e.target.value as VisibilityScope })}
              >
                <option value="PRIVATE">Private (owner &amp; admin only)</option>
                <option value="PUBLIC">Public (authenticated preview)</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pf-file">Attachment (PNG/JPEG/WebP/PDF/DOCX/TXT)</Label>
              <Input
                id="pf-file"
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.pdf,.docx,.txt"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" variant="lime" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Add Portfolio Item
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {!loading && items.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No portfolio items yet"
          description="Showcase verified work examples or project attachments."
        />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="flex items-start justify-between gap-3 p-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <p className="font-semibold">{item.title}</p>
                    <Badge variant="outline">{item.visibility}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">{item.category || "General"}</p>
                  {item.description ? <p className="text-xs">{item.description}</p> : null}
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
