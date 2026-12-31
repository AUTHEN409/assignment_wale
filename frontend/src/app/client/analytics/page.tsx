"use client";

import * as React from "react";
import { Download } from "lucide-react";
import { SimpleBarChart } from "@/components/analytics/simple-bar-chart";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  buildReportExportUrl,
  fetchClientAnalytics,
  type ClientAnalytics,
} from "@/lib/api/analytics";

export default function ClientAnalyticsPage() {
  const [data, setData] = React.useState<ClientAnalytics | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;
    fetchClientAnalytics()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load analytics.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <ProfileShell portal="client" pageTitle="My Analytics & Reports">
      {error ? (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}

      {loading || !data ? (
        <p className="text-sm text-muted-foreground">
          {loading ? "Loading your analytics..." : "Analytics unavailable."}
        </p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Spending</CardDescription>
                <CardTitle className="text-2xl">
                  {data.currency} {Number(data.total_spending).toFixed(2)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Average Order Value</CardDescription>
                <CardTitle className="text-2xl">
                  {data.currency} {Number(data.average_order_value).toFixed(2)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Orders (Completed / Total)</CardDescription>
                <CardTitle className="text-2xl">
                  {data.orders.completed} / {data.orders.total}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Refunds Paid</CardDescription>
                <CardTitle className="text-2xl">
                  {data.currency} {Number(data.refunds_paid).toFixed(2)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Monthly Spending</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  title="Monthly spending"
                  items={data.monthly_spending.map((m) => ({
                    label: m.month,
                    value: Number(m.amount),
                    valueLabel: `${data.currency} ${Number(m.amount).toFixed(2)}`,
                  }))}
                />
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Assignments by Language</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  title="Client assignments by language"
                  items={data.by_language.map((l) => ({ label: l.language, value: l.count }))}
                />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Download Personal Reports</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {(["orders", "finance", "languages"] as const).map((rt) =>
                (["csv", "xlsx", "pdf"] as const).map((fmt) => (
                  <Button key={`${rt}-${fmt}`} asChild size="sm" variant="outline">
                    <a href={buildReportExportUrl(rt, fmt)} download>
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
