"use client";

import * as React from "react";
import Link from "next/link";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchAdminFinanceSummary, type AdminFinanceSummary } from "@/lib/api/accounting";
import { fetchAdminOverview, type AdminOverview } from "@/lib/api/admin-ops";

function getErrMsg(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

export default function AdminPortalPage() {
  const [overview, setOverview] = React.useState<AdminOverview | null>(null);
  const [finance, setFinance] = React.useState<AdminFinanceSummary | null>(null);
  const [widgetErrors, setWidgetErrors] = React.useState<string[]>([]);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      const [oRes, fRes] = await Promise.allSettled([
        fetchAdminOverview(),
        fetchAdminFinanceSummary(),
      ]);
      if (!active) return;

      const errors: string[] = [];
      if (oRes.status === "fulfilled") {
        setOverview(oRes.value);
      } else {
        setOverview(null);
        errors.push(`Overview: ${getErrMsg(oRes.reason, "Failed to load platform overview.")}`);
      }
      if (fRes.status === "fulfilled") {
        setFinance(fRes.value);
      } else {
        setFinance(null);
        errors.push(`Finance: ${getErrMsg(fRes.reason, "Failed to load finance summary.")}`);
      }
      setWidgetErrors(errors);
      setLoading(false);
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <ProfileShell portal="admin" pageTitle="Admin Control Center">
      {widgetErrors.length > 0 ? (
        <div
          role="alert"
          className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200"
        >
          <p className="font-medium">Some admin dashboard widgets could not be loaded:</p>
          <ul className="mt-1 list-disc pl-5 text-xs">
            {widgetErrors.map((msg) => (
              <li key={msg}>{msg}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <Button asChild size="sm"><Link href="/admin/users">Users &amp; Clients</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/verifications">Verifications</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/orders">Orders &amp; Disputes</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/payments">Payments</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/finance">Finance</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/moderation">Moderation</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/settings">Settings</Link></Button>
        <Button asChild size="sm" variant="outline"><Link href="/admin/audit-logs">Audit Logs</Link></Button>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading platform operations overview...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Users (Active / Suspended)</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? `${overview.total_users}` : "—"}
                </CardTitle>
                {overview ? (
                  <p className="text-xs text-muted-foreground">
                    {overview.active_users} active · {overview.suspended_users} suspended
                  </p>
                ) : null}
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Clients / Vendors</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? `${overview.total_clients} / ${overview.total_vendors}` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Verifications</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? overview.pending_vendor_verifications : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Open Moderation Reports</CardDescription>
                <CardTitle className="text-2xl text-amber-600 dark:text-amber-400">
                  {overview ? overview.open_moderation_reports : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Orders</CardDescription>
                <CardTitle className="text-2xl">{overview ? overview.total_orders : "—"}</CardTitle>
                {overview ? (
                  <p className="text-xs text-muted-foreground">
                    {overview.active_orders} active · {overview.completed_orders} completed ·{" "}
                    {overview.cancelled_orders} cancelled
                  </p>
                ) : null}
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Disputes</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? overview.disputed_orders : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Payments / Refunds</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? `${overview.pending_payments} / ${overview.pending_refunds}` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Ledger Reconciliation</CardDescription>
                <div className="pt-1">
                  {finance === null ? (
                    <Badge variant="outline">Unavailable</Badge>
                  ) : (
                    <Badge variant={finance.ledger_balanced ? "default" : "destructive"}>
                      {finance.ledger_balanced ? "Balanced (DR = CR)" : "Check Ledger"}
                    </Badge>
                  )}
                </div>
              </CardHeader>
            </Card>
          </div>

          {finance ? (
            <Card>
              <CardHeader>
                <CardTitle>Finance Snapshot</CardTitle>
                <CardDescription>Verified revenue, commission, payables, and receivables.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <p className="text-xs text-muted-foreground">Verified Revenue</p>
                  <p className="text-lg font-semibold">
                    {finance.currency} {Number(finance.total_verified_revenue).toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Commission Revenue</p>
                  <p className="text-lg font-semibold">
                    {finance.currency} {Number(finance.platform_commission_revenue).toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Writer Payable</p>
                  <p className="text-lg font-semibold">
                    {finance.currency} {Number(finance.writer_payable_balance).toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">Writer Receivables</p>
                  <p className="text-lg font-semibold text-amber-600 dark:text-amber-400">
                    {finance.currency} {Number(finance.writer_receivable_balance).toFixed(2)}
                  </p>
                </div>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Recent Administrative Activity</CardTitle>
              <CardDescription>Latest append-only admin audit events.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {!overview || overview.recent_admin_activity.length === 0 ? (
                <p className="text-muted-foreground">No administrative activity recorded yet.</p>
              ) : (
                overview.recent_admin_activity.map((ev) => (
                  <div key={ev.id} className="flex flex-wrap justify-between gap-2 border-b pb-2 last:border-0">
                    <span>
                      <strong>{ev.action}</strong> ({ev.entity_type}) — {ev.reason ?? "—"}
                    </span>
                    <span className="text-muted-foreground">
                      {new Date(ev.created_at).toLocaleString()}
                    </span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </ProfileShell>
  );
}
