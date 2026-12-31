"use client";

import * as React from "react";
import { Download } from "lucide-react";
import { SimpleBarChart } from "@/components/analytics/simple-bar-chart";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  buildReportExportUrl,
  fetchAdminFinanceAnalytics,
  fetchAdminLanguagesAnalytics,
  fetchAdminOrdersAnalytics,
  fetchAdminOverviewAnalytics,
  type AdminFinanceAnalytics,
  type AdminLanguagesAnalytics,
  type AdminOrdersAnalytics,
  type AdminOverviewAnalytics,
} from "@/lib/api/analytics";

export default function AdminAnalyticsPage() {
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [overview, setOverview] = React.useState<AdminOverviewAnalytics | null>(null);
  const [finance, setFinance] = React.useState<AdminFinanceAnalytics | null>(null);
  const [orders, setOrders] = React.useState<AdminOrdersAnalytics | null>(null);
  const [languages, setLanguages] = React.useState<AdminLanguagesAnalytics | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    const [oRes, fRes, ordRes, lRes] = await Promise.allSettled([
      fetchAdminOverviewAnalytics(startDate, endDate),
      fetchAdminFinanceAnalytics(startDate, endDate),
      fetchAdminOrdersAnalytics(startDate, endDate),
      fetchAdminLanguagesAnalytics(startDate, endDate),
    ]);
    if (oRes.status === "fulfilled") setOverview(oRes.value);
    else setError("Some analytics could not be loaded.");
    if (fRes.status === "fulfilled") setFinance(fRes.value);
    if (ordRes.status === "fulfilled") setOrders(ordRes.value);
    if (lRes.status === "fulfilled") setLanguages(lRes.value);
    setLoading(false);
  }, [startDate, endDate]);

  React.useEffect(() => {
    void load();
  }, [load]);

  return (
    <ProfileShell portal="admin" pageTitle="Analytics & Report Center">
      {error ? (
        <div role="alert" className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200">
          {error}
        </div>
      ) : null}

      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label className="block text-xs text-muted-foreground mb-1">Start Date</label>
          <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="w-40" />
        </div>
        <div>
          <label className="block text-xs text-muted-foreground mb-1">End Date</label>
          <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="w-40" />
        </div>
        <Button size="sm" variant="outline" onClick={() => void load()}>Apply</Button>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading platform analytics...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Gross Transaction Value</CardDescription>
                <CardTitle className="text-2xl">
                  INR {Number(finance?.gross_transaction_value ?? 0).toFixed(2)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Platform Commission Revenue</CardDescription>
                <CardTitle className="text-2xl text-emerald-600 dark:text-emerald-400">
                  INR {Number(finance?.platform_commission_earned ?? 0).toFixed(2)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Users (Verified Vendors)</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? `${overview.total_users} (${overview.verified_vendors})` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Completed / Total Orders</CardDescription>
                <CardTitle className="text-2xl">
                  {overview ? `${overview.orders.completed} / ${overview.orders.total}` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Language Demand (Assignments)</CardTitle>
                <CardDescription>Hindi vs English assignment volume (historical NULL shown as UNSPECIFIED).</CardDescription>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  title="Assignments by language"
                  items={(languages?.assignments_by_language ?? []).map((x) => ({
                    label: x.language,
                    value: x.count,
                  }))}
                />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Orders by Category</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  title="Orders by category"
                  items={(orders?.by_category ?? []).map((x) => ({
                    label: x.category,
                    value: x.count,
                  }))}
                />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Report Export Center</CardTitle>
              <CardDescription>Download filtered platform reports in CSV, XLSX, or PDF format.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {(["orders", "finance", "languages"] as const).map((rt) =>
                (["csv", "xlsx", "pdf"] as const).map((fmt) => (
                  <Button key={`${rt}-${fmt}`} asChild size="sm" variant="outline">
                    <a href={buildReportExportUrl(rt, fmt, startDate, endDate)} download>
                      <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      {rt.toUpperCase()} ({fmt.toUpperCase()})
                    </a>
                  </Button>
                )),
              )}
            </CardContent>
          </Card>
        </>
      )}
    </ProfileShell>
  );
}
