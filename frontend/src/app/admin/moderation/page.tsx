"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  createAdminAnnouncement,
  fetchActiveAnnouncements,
  fetchAdminModerationReports,
  reviewAdminModerationReport,
  toggleAdminAnnouncement,
  type ModerationReport,
  type PlatformAnnouncement,
} from "@/lib/api/admin-ops";
import {
  fetchAdminReviews,
  moderateAdminReview,
  type OrderReviewDetail,
} from "@/lib/api/reviews";

export default function AdminModerationPage() {
  const [reports, setReports] = React.useState<ModerationReport[]>([]);
  const [announcements, setAnnouncements] = React.useState<PlatformAnnouncement[]>([]);
  const [reviews, setReviews] = React.useState<OrderReviewDetail[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const [title, setTitle] = React.useState("");
  const [body, setBody] = React.useState("");
  const [audience, setAudience] = React.useState<"ALL" | "CLIENTS" | "VENDORS">("ALL");

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    const [rRes, aRes, revRes] = await Promise.allSettled([
      fetchAdminModerationReports(),
      fetchActiveAnnouncements(),
      fetchAdminReviews(false),
    ]);
    if (rRes.status === "fulfilled") setReports(rRes.value);
    else setError(rRes.reason instanceof Error ? rRes.reason.message : "Failed to load reports.");
    if (aRes.status === "fulfilled") setAnnouncements(aRes.value);
    if (revRes.status === "fulfilled") setReviews(revRes.value);
    setLoading(false);
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleReview(reportId: string, status: "RESOLVED" | "DISMISSED", actionTaken?: string) {
    const notes = window.prompt("Enter admin moderation notes (min 3 chars):");
    if (!notes || notes.trim().length < 3) return;
    try {
      setError(null);
      await reviewAdminModerationReport(reportId, {
        status,
        action_taken: actionTaken,
        admin_notes: notes.trim(),
      });
      setNotice(`Report marked ${status}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to review report.");
    }
  }

  async function handleAnnouncement(e: React.FormEvent) {
    e.preventDefault();
    try {
      setError(null);
      await createAdminAnnouncement({
        title: title.trim(),
        body: body.trim(),
        target_audience: audience,
        is_active: true,
      });
      setTitle("");
      setBody("");
      setNotice("Announcement published.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish announcement.");
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Moderation & Announcements">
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

      <Card>
        <CardHeader>
          <CardTitle>Moderation Reports Queue</CardTitle>
          <CardDescription>
            Non-destructive content moderation for reports, portfolios, media, and verified order
            reviews (all actions require a reason and write to the audit log).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading reports...</p>
          ) : reports.length === 0 ? (
            <p className="text-sm text-muted-foreground">No moderation reports submitted.</p>
          ) : (
            reports.map((r) => (
              <div key={r.id} className="rounded-lg border p-3 text-sm space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">
                    {r.entity_type} — {r.reason}
                  </span>
                  <Badge variant="outline">{r.status}</Badge>
                </div>
                {r.description ? <p className="text-xs text-muted-foreground">{r.description}</p> : null}
                <div className="flex flex-wrap gap-2">
                  {["PORTFOLIO_ITEM", "MEDIA_FILE", "ORDER_REVIEW"].includes(r.entity_type) ? (
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => void handleReview(r.id, "RESOLVED", "HIDE_CONTENT")}
                    >
                      Hide Content &amp; Resolve
                    </Button>
                  ) : null}
                  <Button size="sm" onClick={() => void handleReview(r.id, "RESOLVED")}>
                    Resolve
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleReview(r.id, "DISMISSED")}>
                    Dismiss
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Verified Order Reviews Moderation</CardTitle>
          <CardDescription>
            Hide or restore completed-order reviews with a mandatory reason (logged to AdminAuditEvent).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading reviews...</p>
          ) : reviews.length === 0 ? (
            <p className="text-sm text-muted-foreground">No reviews submitted yet.</p>
          ) : (
            reviews.map((rev) => (
              <div key={rev.id} className="space-y-2 rounded-lg border p-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">
                    {rev.rating} / 5 stars · Order {rev.order_id.slice(0, 8)}
                  </span>
                  <Badge variant="outline">{rev.is_hidden ? "HIDDEN" : "VISIBLE"}</Badge>
                </div>
                {rev.comment ? <p className="whitespace-pre-wrap text-muted-foreground">{rev.comment}</p> : null}
                {rev.moderation_reason ? (
                  <p className="text-xs text-muted-foreground">Last reason: {rev.moderation_reason}</p>
                ) : null}
                <Button
                  size="sm"
                  variant={rev.is_hidden ? "outline" : "destructive"}
                  onClick={async () => {
                    const reason = window.prompt(
                      `Enter reason to ${rev.is_hidden ? "restore" : "hide"} this review (min 5 chars):`,
                    );
                    if (!reason || reason.trim().length < 5) return;
                    try {
                      setError(null);
                      await moderateAdminReview(rev.id, !rev.is_hidden, reason.trim());
                      setNotice(rev.is_hidden ? "Review restored." : "Review hidden.");
                      await load();
                    } catch (err) {
                      setError(err instanceof Error ? err.message : "Moderation failed.");
                    }
                  }}
                >
                  {rev.is_hidden ? "Restore Review" : "Hide Review"}
                </Button>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Platform Announcements</CardTitle>
          <CardDescription>Publish targeted operational notices to clients or vendors.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAnnouncement} className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="ann-title">Title</Label>
              <Input id="ann-title" value={title} onChange={(e) => setTitle(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ann-audience">Audience</Label>
              <select
                id="ann-audience"
                value={audience}
                onChange={(e) => setAudience(e.target.value as "ALL" | "CLIENTS" | "VENDORS")}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="ALL">All Users</option>
                <option value="CLIENTS">Clients Only</option>
                <option value="VENDORS">Vendors Only</option>
              </select>
            </div>
            <div className="space-y-1 sm:col-span-2">
              <Label htmlFor="ann-body">Message</Label>
              <Input id="ann-body" value={body} onChange={(e) => setBody(e.target.value)} required />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" size="sm">Publish Announcement</Button>
            </div>
          </form>

          {announcements.length > 0 ? (
            <div className="space-y-2 pt-2">
              {announcements.map((a) => (
                <div key={a.id} className="flex items-center justify-between gap-2 rounded-md border p-3 text-sm">
                  <div>
                    <p className="font-medium">{a.title} <Badge variant="outline">{a.target_audience}</Badge></p>
                    <p className="text-xs text-muted-foreground">{a.body}</p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => void toggleAdminAnnouncement(a.id).then(() => load())}
                  >
                    Deactivate
                  </Button>
                </div>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
