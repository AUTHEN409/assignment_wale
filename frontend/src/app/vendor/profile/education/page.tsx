"use client";

import * as React from "react";
import { GraduationCap, Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError } from "@/lib/api/client";
import { vendorProfileApi, type VendorEducation } from "@/lib/api/profiles";

export default function VendorEducationPage() {
  const [items, setItems] = React.useState<VendorEducation[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [form, setForm] = React.useState({
    qualification: "",
    degree_course: "",
    institution: "",
    field_of_study: "",
    start_year: String(new Date().getFullYear() - 2),
    completion_year: String(new Date().getFullYear()),
    currently_studying: false,
  });

  const load = React.useCallback(async () => {
    try {
      setItems(await vendorProfileApi.listEducation());
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        toast.error("Please create your vendor profile first.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await vendorProfileApi.createEducation({
        qualification: form.qualification.trim(),
        degree_course: form.degree_course.trim(),
        institution: form.institution.trim(),
        field_of_study: form.field_of_study.trim(),
        start_year: Number(form.start_year),
        completion_year: form.currently_studying ? null : Number(form.completion_year),
        currently_studying: form.currently_studying,
      });
      setForm({
        qualification: "",
        degree_course: "",
        institution: "",
        field_of_study: "",
        start_year: String(new Date().getFullYear() - 2),
        completion_year: String(new Date().getFullYear()),
        currently_studying: false,
      });
      toast.success("Education record added");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to add education.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this education record?")) return;
    try {
      await vendorProfileApi.deleteEducation(id);
      toast.success("Education record deleted");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Delete failed.");
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Education">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Add Education Record</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleAdd(e)} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="edu-qual">Qualification *</Label>
              <Input
                id="edu-qual"
                required
                placeholder="Bachelor's / Master's / PhD"
                value={form.qualification}
                onChange={(e) => setForm({ ...form, qualification: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="edu-deg">Degree / Course *</Label>
              <Input
                id="edu-deg"
                required
                placeholder="B.Tech / M.Sc."
                value={form.degree_course}
                onChange={(e) => setForm({ ...form, degree_course: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="edu-inst">Institution *</Label>
              <Input
                id="edu-inst"
                required
                value={form.institution}
                onChange={(e) => setForm({ ...form, institution: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="edu-field">Field of Study *</Label>
              <Input
                id="edu-field"
                required
                value={form.field_of_study}
                onChange={(e) => setForm({ ...form, field_of_study: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="edu-start">Start Year *</Label>
              <Input
                id="edu-start"
                type="number"
                required
                min={1950}
                max={2100}
                value={form.start_year}
                onChange={(e) => setForm({ ...form, start_year: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="edu-end">Completion Year</Label>
              <Input
                id="edu-end"
                type="number"
                min={1950}
                max={2110}
                disabled={form.currently_studying}
                value={form.completion_year}
                onChange={(e) => setForm({ ...form, completion_year: e.target.value })}
              />
            </div>
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <input
                type="checkbox"
                checked={form.currently_studying}
                onChange={(e) => setForm({ ...form, currently_studying: e.target.checked })}
              />
              Currently studying
            </label>
            <div className="sm:col-span-2">
              <Button type="submit" variant="lime" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Add Education
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {!loading && items.length === 0 ? (
        <EmptyState
          icon={GraduationCap}
          title="No education records yet"
          description="Add your academic qualifications to improve profile completion."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="flex items-center justify-between gap-4 p-4">
                <div>
                  <p className="font-semibold">
                    {item.qualification} — {item.degree_course}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {item.institution} · {item.field_of_study} ({item.start_year} –{" "}
                    {item.currently_studying ? "Present" : item.completion_year})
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
