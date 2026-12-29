"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { vendorProfileApi } from "@/lib/api/profiles";

const DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];

export default function VendorAvailabilityPage() {
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [isAvailable, setIsAvailable] = React.useState(true);
  const [preferredWorkingHours, setPreferredWorkingHours] = React.useState("");
  const [timezone, setTimezone] = React.useState("");
  const [maxWorkload, setMaxWorkload] = React.useState("");
  const [weekly, setWeekly] = React.useState<Record<string, string>>({});

  React.useEffect(() => {
    vendorProfileApi
      .getAvailability()
      .then((a) => {
        setIsAvailable(a.is_available);
        setPreferredWorkingHours(a.preferred_working_hours || "");
        setTimezone(a.timezone || "");
        setMaxWorkload(a.max_workload_preference != null ? String(a.max_workload_preference) : "");
        setWeekly(a.weekly_availability || {});
      })
      .catch(() => {
        toast.error("Create your vendor profile first to configure availability.");
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await vendorProfileApi.updateAvailability({
        is_available: isAvailable,
        preferred_working_hours: preferredWorkingHours.trim() || null,
        timezone: timezone.trim() || null,
        max_workload_preference: maxWorkload ? Number(maxWorkload) : null,
        weekly_availability: weekly,
      });
      toast.success("Availability updated");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to save availability.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Availability">
      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Availability &amp; Workload</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSave(e)} className="space-y-4">
              <label className="flex items-center gap-2 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={isAvailable}
                  onChange={(e) => setIsAvailable(e.target.checked)}
                />
                Currently available for academic requests
              </label>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="av-tz">Time Zone</Label>
                  <Input
                    id="av-tz"
                    placeholder="Asia/Kolkata"
                    value={timezone}
                    onChange={(e) => setTimezone(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="av-hours">Preferred Working Hours</Label>
                  <Input
                    id="av-hours"
                    placeholder="18:00 - 22:00"
                    value={preferredWorkingHours}
                    onChange={(e) => setPreferredWorkingHours(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="av-max">Max Workload (tasks)</Label>
                  <Input
                    id="av-max"
                    type="number"
                    min={1}
                    max={50}
                    value={maxWorkload}
                    onChange={(e) => setMaxWorkload(e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-2 border-t border-border pt-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Weekly Schedule
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {DAYS.map((day) => (
                    <div key={day} className="flex items-center gap-2">
                      <span className="w-24 text-xs capitalize text-muted-foreground">{day}</span>
                      <Input
                        placeholder="e.g. 18:00-21:00 or Off"
                        value={weekly[day] || ""}
                        onChange={(e) => setWeekly({ ...weekly, [day]: e.target.value })}
                      />
                    </div>
                  ))}
                </div>
              </div>

              <Button type="submit" variant="lime" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save Availability
              </Button>
            </form>
          </CardContent>
        </Card>
      )}
    </ProfileShell>
  );
}
