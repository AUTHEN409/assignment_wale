"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { apiRequest } from "@/lib/api/client";

interface VerificationQueueItem {
  vendor_profile_id: string;
  user_id: string;
  display_name: string;
  headline: string | null;
  status: string;
  completion_percentage: number;
  submitted_at: string | null;
  updated_at: string;
}

interface VerificationListResponse {
  items: VerificationQueueItem[];
  total: number;
  page: number;
  page_size: number;
}

interface VerificationDetail {
  id: string;
  display_name: string;
  headline: string | null;
  bio: string | null;
  status: string;
  completion_percentage: number;
  city: string | null;
  state: string | null;
  education?: { institution: string; degree: string; field_of_study?: string | null }[];
  samples?: { id: string; title: string; sample_type: string }[];
  portfolio_items?: { id: string; title: string; category?: string | null }[];
}

export default function AdminVerificationsPage() {
  const [items, setItems] = React.useState<VerificationQueueItem[]>([]);
  const [selected, setSelected] = React.useState<VerificationDetail | null>(null);
  const [statusFilter, setStatusFilter] = React.useState<string>("SUBMITTED");
  const [reason, setReason] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const loadQueue = React.useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}&page=1&page_size=50` : "?page=1&page_size=50";
      const res = await apiRequest<VerificationListResponse>(`/admin/vendor-verifications${qs}`);
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load verification queue.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  React.useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  async function inspectVendor(vendorProfileId: string) {
    try {
      setError(null);
      setNotice(null);
      const detail = await apiRequest<VerificationDetail>(
        `/admin/vendor-verifications/${vendorProfileId}`,
      );
      setSelected(detail);
      setReason("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load vendor details.");
    }
  }

  async function handleDecision(action: "approve" | "reject") {
    if (!selected) return;
    if (action === "reject" && reason.trim().length < 3) {
      setError("A rejection reason (at least 3 characters) is required.");
      return;
    }
    const confirmed = window.confirm(
      action === "approve"
        ? `Approve and verify writer profile "${selected.display_name}"?`
        : `Reject writer profile "${selected.display_name}"?`,
    );
    if (!confirmed) return;

    try {
      setBusy(true);
      setError(null);
      setNotice(null);
      await apiRequest(`/admin/vendor-verifications/${selected.id}/${action}`, {
        method: "POST",
        body: JSON.stringify({
          reason: action === "approve" ? reason.trim() || "Profile verified by admin." : reason.trim(),
        }),
      });
      setNotice(
        action === "approve"
          ? `Approved "${selected.display_name}".`
          : `Rejected "${selected.display_name}".`,
      );
      setSelected(null);
      setReason("");
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} vendor.`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Vendor Verifications">
      {error ? (
        <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {["SUBMITTED", "UNDER_REVIEW", "VERIFIED", "REJECTED", ""].map((st) => (
          <Button
            key={st || "ALL"}
            size="sm"
            variant={statusFilter === st ? "default" : "outline"}
            onClick={() => setStatusFilter(st)}
          >
            {st || "ALL"}
          </Button>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Verification Queue</CardTitle>
            <CardDescription>Select a writer profile to inspect details and decide.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {loading ? (
              <p className="text-sm text-muted-foreground">Loading verification queue...</p>
            ) : items.length === 0 ? (
              <p className="text-sm text-muted-foreground">No vendor profiles in this status.</p>
            ) : (
              items.map((item) => (
                <button
                  key={item.vendor_profile_id}
                  type="button"
                  onClick={() => void inspectVendor(item.vendor_profile_id)}
                  className="flex w-full items-center justify-between rounded-md border p-3 text-left text-sm hover:bg-accent"
                >
                  <div>
                    <p className="font-medium">{item.display_name}</p>
                    <p className="text-xs text-muted-foreground">
                      Completion: {item.completion_percentage}%
                    </p>
                  </div>
                  <Badge variant="outline">{item.status}</Badge>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Profile Review</CardTitle>
            <CardDescription>Submitted profile evidence and review controls.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!selected ? (
              <p className="text-sm text-muted-foreground">
                Choose a vendor from the queue to inspect submitted details.
              </p>
            ) : (
              <>
                <div className="space-y-1 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-base font-semibold">{selected.display_name}</h3>
                    <Badge variant="outline">{selected.status}</Badge>
                  </div>
                  {selected.headline ? (
                    <p className="text-muted-foreground">{selected.headline}</p>
                  ) : null}
                  {selected.bio ? <p className="text-xs">{selected.bio}</p> : null}
                  <p className="text-xs text-muted-foreground">
                    Location: {[selected.city, selected.state].filter(Boolean).join(", ") || "—"} |
                    Completion: {selected.completion_percentage}%
                  </p>
                </div>

                {selected.education && selected.education.length > 0 ? (
                  <div className="space-y-1 text-xs">
                    <p className="font-semibold">Education</p>
                    {selected.education.map((ed, i) => (
                      <p key={i} className="text-muted-foreground">
                        {ed.degree} — {ed.institution}
                      </p>
                    ))}
                  </div>
                ) : null}

                {selected.samples && selected.samples.length > 0 ? (
                  <div className="space-y-1 text-xs">
                    <p className="font-semibold">Work Samples ({selected.samples.length})</p>
                    {selected.samples.map((s) => (
                      <p key={s.id} className="text-muted-foreground">
                        {s.title} ({s.sample_type})
                      </p>
                    ))}
                  </div>
                ) : null}

                <div className="space-y-1.5">
                  <Label htmlFor="verification-reason">Admin Review Notes / Reason</Label>
                  <Input
                    id="verification-reason"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Required for rejection; optional note for approval"
                  />
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={busy}
                    onClick={() => void handleDecision("approve")}
                  >
                    Approve &amp; Verify
                  </Button>
                  <Button
                    variant="destructive"
                    disabled={busy}
                    onClick={() => void handleDecision("reject")}
                  >
                    Reject
                  </Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </ProfileShell>
  );
}
