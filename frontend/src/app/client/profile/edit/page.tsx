"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Loader2, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { clientProfileApi, type ClientProfile } from "@/lib/api/profiles";

export default function ClientProfileEditPage() {
  const router = useRouter();
  const [exists, setExists] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const [photoId, setPhotoId] = React.useState<string | null>(null);
  const [form, setForm] = React.useState({
    display_name: "",
    phone_number: "",
    preferred_language: "",
    preferred_communication_language: "",
    country: "",
    state: "",
    city: "",
    timezone: "",
    bio: "",
  });

  React.useEffect(() => {
    let cancelled = false;
    clientProfileApi
      .get()
      .then((p: ClientProfile) => {
        if (cancelled) return;
        setExists(true);
        setPhotoId(p.photo_media_id);
        setForm({
          display_name: p.display_name || "",
          phone_number: p.phone_number || "",
          preferred_language: p.preferred_language || "",
          preferred_communication_language: p.preferred_communication_language || "",
          country: p.country || "",
          state: p.state || "",
          city: p.city || "",
          timezone: p.timezone || "",
          bio: p.bio || "",
        });
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.status === 404) {
          setExists(false);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        display_name: form.display_name.trim(),
        phone_number: form.phone_number.trim() || null,
        preferred_language: form.preferred_language.trim() || null,
        preferred_communication_language: form.preferred_communication_language.trim() || null,
        country: form.country.trim() || null,
        state: form.state.trim() || null,
        city: form.city.trim() || null,
        timezone: form.timezone.trim() || null,
        bio: form.bio.trim() || null,
      };
      if (exists) {
        await clientProfileApi.update(payload);
        toast.success("Client profile updated");
      } else {
        await clientProfileApi.create(payload);
        setExists(true);
        toast.success("Client profile created");
      }
      router.push("/client/profile");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!exists) {
      toast.error("Please save your profile details first before uploading a photo.");
      return;
    }
    setUploading(true);
    try {
      const updated = await clientProfileApi.uploadPhoto(file);
      setPhotoId(updated.photo_media_id);
      toast.success("Profile photo uploaded");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Photo upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleRemovePhoto = async () => {
    if (!confirm("Remove your profile photo?")) return;
    try {
      await clientProfileApi.removePhoto();
      setPhotoId(null);
      toast.success("Profile photo removed");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to remove photo.");
    }
  };

  return (
    <ProfileShell portal="client" pageTitle={exists ? "Edit Client Profile" : "Create Client Profile"}>
      {loading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <form onSubmit={(e) => void handleSave(e)} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Profile Photo</CardTitle>
              <CardDescription>PNG, JPEG, or WebP up to 5 MB. Stored privately.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-input bg-background px-4 py-2 text-sm font-medium hover:bg-secondary">
                {uploading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="h-4 w-4" />
                )}
                {photoId ? "Change Photo" : "Upload Photo"}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="sr-only"
                  onChange={(e) => void handlePhotoUpload(e)}
                  disabled={uploading || !exists}
                />
              </label>
              {photoId ? (
                <Button type="button" variant="outline" size="sm" onClick={() => void handleRemovePhoto()}>
                  <Trash2 className="h-4 w-4" />
                  Remove
                </Button>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Identity &amp; Preferences</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="cp-name">Display Name *</Label>
                <Input
                  id="cp-name"
                  required
                  minLength={2}
                  value={form.display_name}
                  onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-phone">Phone Number (Private)</Label>
                <Input
                  id="cp-phone"
                  value={form.phone_number}
                  onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-tz">Time Zone</Label>
                <Input
                  id="cp-tz"
                  placeholder="e.g. Asia/Kolkata"
                  value={form.timezone}
                  onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-lang">Preferred Language</Label>
                <Input
                  id="cp-lang"
                  placeholder="English"
                  value={form.preferred_language}
                  onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-comm-lang">Communication Language</Label>
                <Input
                  id="cp-comm-lang"
                  placeholder="English / Hindi"
                  value={form.preferred_communication_language}
                  onChange={(e) =>
                    setForm({ ...form, preferred_communication_language: e.target.value })
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-country">Country</Label>
                <Input
                  id="cp-country"
                  value={form.country}
                  onChange={(e) => setForm({ ...form, country: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-state">State</Label>
                <Input
                  id="cp-state"
                  value={form.state}
                  onChange={(e) => setForm({ ...form, state: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="cp-city">City</Label>
                <Input
                  id="cp-city"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="cp-bio">About Me / Bio</Label>
                <textarea
                  id="cp-bio"
                  rows={4}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  value={form.bio}
                  onChange={(e) => setForm({ ...form, bio: e.target.value })}
                />
              </div>
            </CardContent>
          </Card>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => router.push("/client/profile")}>
              Cancel
            </Button>
            <Button type="submit" variant="lime" disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {exists ? "Save Changes" : "Create Profile"}
            </Button>
          </div>
        </form>
      )}
    </ProfileShell>
  );
}
