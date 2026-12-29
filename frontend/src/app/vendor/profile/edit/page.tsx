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
import {
  CONFIGURABLE_SUBJECTS,
  vendorProfileApi,
  WORK_PREFERENCE_OPTIONS,
  type Proficiency,
  type WorkPreference,
} from "@/lib/api/profiles";
import { cn } from "@/lib/utils";

export default function VendorProfileEditPage() {
  const router = useRouter();
  const [exists, setExists] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const [photoId, setPhotoId] = React.useState<string | null>(null);

  const [form, setForm] = React.useState({
    display_name: "",
    headline: "",
    bio: "",
    country: "",
    state: "",
    city: "",
    preferred_language: "",
    total_experience_years: "",
    experience_description: "",
    work_history: "",
  });
  const [workPrefs, setWorkPrefs] = React.useState<WorkPreference[]>([]);
  const [selectedSubjects, setSelectedSubjects] = React.useState<string[]>([]);
  const [customSubject, setCustomSubject] = React.useState("");
  const [languages, setLanguages] = React.useState<{ language: string; proficiency: Proficiency }[]>([
    { language: "English", proficiency: "FLUENT" },
  ]);

  React.useEffect(() => {
    let cancelled = false;
    vendorProfileApi
      .get()
      .then((p) => {
        if (cancelled) return;
        setExists(true);
        setPhotoId(p.photo_media_id);
        setForm({
          display_name: p.display_name || "",
          headline: p.headline || "",
          bio: p.bio || "",
          country: p.country || "",
          state: p.state || "",
          city: p.city || "",
          preferred_language: p.preferred_language || "",
          total_experience_years:
            p.total_experience_years != null ? String(p.total_experience_years) : "",
          experience_description: p.experience_description || "",
          work_history: p.work_history || "",
        });
        setWorkPrefs(p.work_preferences || []);
        setSelectedSubjects(p.subjects.map((s) => s.subject));
        if (p.languages.length) {
          setLanguages(p.languages.map((l) => ({ language: l.language, proficiency: l.proficiency })));
        }
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.status === 404) setExists(false);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const toggleWorkPref = (val: WorkPreference) => {
    setWorkPrefs((prev) =>
      prev.includes(val) ? prev.filter((item) => item !== val) : [...prev, val]
    );
  };

  const toggleSubject = (subj: string) => {
    setSelectedSubjects((prev) =>
      prev.includes(subj) ? prev.filter((item) => item !== subj) : [...prev, subj]
    );
  };

  const addCustomSubject = () => {
    const trimmed = customSubject.trim();
    if (trimmed && !selectedSubjects.includes(trimmed)) {
      setSelectedSubjects((prev) => [...prev, trimmed]);
    }
    setCustomSubject("");
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        display_name: form.display_name.trim(),
        headline: form.headline.trim() || null,
        bio: form.bio.trim() || null,
        country: form.country.trim() || null,
        state: form.state.trim() || null,
        city: form.city.trim() || null,
        preferred_language: form.preferred_language.trim() || null,
        total_experience_years: form.total_experience_years
          ? Number(form.total_experience_years)
          : null,
        experience_description: form.experience_description.trim() || null,
        work_history: form.work_history.trim() || null,
        work_preferences: workPrefs,
      };
      if (exists) {
        await vendorProfileApi.update(payload);
      } else {
        await vendorProfileApi.create(payload);
        setExists(true);
      }
      await Promise.all([
        vendorProfileApi.replaceSubjects(selectedSubjects.map((subject) => ({ subject }))),
        vendorProfileApi.replaceLanguages(languages.filter((l) => l.language.trim())),
      ]);
      toast.success("Vendor profile saved");
      router.push("/vendor/profile");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to save vendor profile.");
    } finally {
      setSaving(false);
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!exists) {
      toast.error("Save your vendor profile first before uploading a photo.");
      return;
    }
    setUploading(true);
    try {
      const updated = await vendorProfileApi.uploadPhoto(file);
      setPhotoId(updated.photo_media_id);
      toast.success("Profile photo uploaded");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <ProfileShell
      portal="vendor"
      pageTitle={exists ? "Edit Vendor Profile" : "Create Vendor Profile"}
    >
      {loading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <form onSubmit={(e) => void handleSave(e)} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Profile Photograph</CardTitle>
              <CardDescription>PNG, JPEG, or WebP up to 5 MB.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-input bg-background px-4 py-2 text-sm font-medium hover:bg-secondary">
                {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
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
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={async () => {
                    if (!confirm("Remove profile photo?")) return;
                    await vendorProfileApi.removePhoto();
                    setPhotoId(null);
                    toast.success("Photo removed");
                  }}
                >
                  <Trash2 className="h-4 w-4" />
                  Remove
                </Button>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Identity &amp; Experience</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="vp-name">Display Name *</Label>
                <Input
                  id="vp-name"
                  required
                  minLength={2}
                  value={form.display_name}
                  onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="vp-headline">Professional Headline</Label>
                <Input
                  id="vp-headline"
                  placeholder="e.g. Applied Mathematics Tutor & Technical Editor"
                  value={form.headline}
                  onChange={(e) => setForm({ ...form, headline: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="vp-bio">About Me / Bio</Label>
                <textarea
                  id="vp-bio"
                  rows={4}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  value={form.bio}
                  onChange={(e) => setForm({ ...form, bio: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="vp-country">Country</Label>
                <Input
                  id="vp-country"
                  value={form.country}
                  onChange={(e) => setForm({ ...form, country: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="vp-state">State</Label>
                <Input
                  id="vp-state"
                  value={form.state}
                  onChange={(e) => setForm({ ...form, state: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="vp-city">City</Label>
                <Input
                  id="vp-city"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="vp-exp">Total Experience (Years)</Label>
                <Input
                  id="vp-exp"
                  type="number"
                  min={0}
                  max={70}
                  step="0.5"
                  value={form.total_experience_years}
                  onChange={(e) => setForm({ ...form, total_experience_years: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="vp-exp-desc">Experience Description</Label>
                <textarea
                  id="vp-exp-desc"
                  rows={2}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  value={form.experience_description}
                  onChange={(e) => setForm({ ...form, experience_description: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="vp-work-history">Relevant Work History</Label>
                <textarea
                  id="vp-work-history"
                  rows={3}
                  className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  value={form.work_history}
                  onChange={(e) => setForm({ ...form, work_history: e.target.value })}
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Subject Expertise</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-2">
                {Array.from(new Set([...CONFIGURABLE_SUBJECTS, ...selectedSubjects])).map((subj) => {
                  const active = selectedSubjects.includes(subj);
                  return (
                    <button
                      key={subj}
                      type="button"
                      onClick={() => toggleSubject(subj)}
                      className={cn(
                        "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                        active
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-background text-muted-foreground hover:bg-secondary"
                      )}
                    >
                      {subj}
                    </button>
                  );
                })}
              </div>
              <div className="flex gap-2">
                <Input
                  placeholder="Add custom subject"
                  value={customSubject}
                  onChange={(e) => setCustomSubject(e.target.value)}
                />
                <Button type="button" variant="outline" onClick={addCustomSubject}>
                  Add
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Work Preferences</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {WORK_PREFERENCE_OPTIONS.map((opt) => {
                const active = workPrefs.includes(opt.value);
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => toggleWorkPref(opt.value)}
                    className={cn(
                      "rounded-md border px-3 py-2 text-left text-xs font-semibold transition-colors",
                      active
                        ? "border-accent bg-accent text-accent-foreground"
                        : "border-border bg-background text-muted-foreground hover:bg-secondary"
                    )}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Languages</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {languages.map((lang, idx) => (
                <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <Input
                    placeholder="Language (e.g. Hindi, English)"
                    value={lang.language}
                    onChange={(e) => {
                      const next = [...languages];
                      next[idx] = { ...lang, language: e.target.value };
                      setLanguages(next);
                    }}
                  />
                  <select
                    className="h-10 rounded-md border border-input bg-background px-3 text-sm"
                    value={lang.proficiency}
                    onChange={(e) => {
                      const next = [...languages];
                      next[idx] = { ...lang, proficiency: e.target.value as Proficiency };
                      setLanguages(next);
                    }}
                  >
                    <option value="BASIC">Basic</option>
                    <option value="CONVERSATIONAL">Conversational</option>
                    <option value="FLUENT">Fluent</option>
                    <option value="NATIVE">Native</option>
                  </select>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setLanguages((prev) => prev.filter((_, i) => i !== idx))}
                  >
                    Remove
                  </Button>
                </div>
              ))}
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  setLanguages((prev) => [...prev, { language: "Hindi", proficiency: "FLUENT" }])
                }
              >
                + Add Language
              </Button>
            </CardContent>
          </Card>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => router.push("/vendor/profile")}>
              Cancel
            </Button>
            <Button type="submit" variant="lime" disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Save Vendor Profile
            </Button>
          </div>
        </form>
      )}
    </ProfileShell>
  );
}
