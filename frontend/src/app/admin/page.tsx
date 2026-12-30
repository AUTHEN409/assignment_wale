"use client";

import * as React from "react";
import Link from "next/link";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  fetchAdminFinanceSummary,
  fetchAdminRefunds,
  type AdminFinanceSummary,
  type ManualRefund,
} from "@/lib/api/accounting";
import { apiRequest } from "@/lib/api/client";

function getErrMsg(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

export default function AdminPortalPage() {
  const [finance, setFinance] = React.useState<AdminFinanceSummary | null>(null);
  const [refunds, setRefunds] = React.useState<ManualRefund[] | null>(null);
  const [pendingVerifications, setPendingVerifications] = React.useState<number | null>(null);
  const [pendingPayments, setPendingPayments] = React.useState<number | null>(null);
  const [activeDisputes, setActiveDisputes] = React.useState<number | null>(null);
  const [widgetErrors, setWidgetErrors] = React.useState<string[]>([]);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      const [fRes, rRes, vRes, pRes, oRes] = await Promise.allSettled([
        fetchAdminFinanceSummary(),
        fetchAdminRefunds(),
        apiRequest<{ total?: number; items?: unknown[] }>(
          "/admin/vendor-verifications?status=SUBMITTED&page=1&page_size=1",
        ),
        apiRequest<{ total?: number; items?: unknown[] }>(
          "/admin/payments?status=SUBMITTED&page=1&page_size=1",
        ),
        apiRequest<{ total?: number; items?: unknown[] }>(
          "/admin/orders?status=DISPUTED&page=1&page_size=1",
        ),
      ]);
      if (!active) return;

      const errors: string[] = [];

      if (fRes.status === "fulfilled") {
        setFinance(fRes.value);
      } else {
        setFinance(null);
        errors.push(`Finance summary: ${getErrMsg(fRes.reason, "Failed to load finance summary.")}`);
      }

      if (rRes.status === "fulfilled") {
        setRefunds(Array.isArray(rRes.value) ? rRes.value : []);
      } else {
        setRefunds(null);
        errors.push(`Refunds: ${getErrMsg(rRes.reason, "Failed to load refunds.")}`);
      }

      if (vRes.status === "fulfilled") {
        setPendingVerifications(Number(vRes.value.total ?? vRes.value.items?.length ?? 0));
      } else {
        setPendingVerifications(null);
        errors.push(
          `Verifications: ${getErrMsg(vRes.reason, "Failed to load pending verifications.")}`,
        );
      }

      if (pRes.status === "fulfilled") {
        setPendingPayments(Number(pRes.value.total ?? pRes.value.items?.length ?? 0));
      } else {
        setPendingPayments(null);
        errors.push(`Payments: ${getErrMsg(pRes.reason, "Failed to load pending payments.")}`);
      }

      if (oRes.status === "fulfilled") {
        setActiveDisputes(Number(oRes.value.total ?? oRes.value.items?.length ?? 0));
      } else {
        setActiveDisputes(null);
        errors.push(`Disputes: ${getErrMsg(oRes.reason, "Failed to load active disputes.")}`);
      }

      setWidgetErrors(errors);
      setLoading(false);
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  const unverifiedDestRefunds =
    refunds === null
      ? null
      : refunds.filter((r) => r.status === "REQUESTED" && !r.destination_verified).length;
  const pendingRefunds =
    refunds === null ? null : refunds.filter((r) => ["REQUESTED", "APPROVED"].includes(r.status)).length;

  return (
    <ProfileShell portal="admin" pageTitle="Admin Dashboard">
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

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link href="/admin/verifications">Vendor Verifications</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/payments">Manual Payments</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/finance">Finance &amp; Ledger</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/orders">Orders &amp; Disputes</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/admin/service-areas">Service Areas</Link>
        </Button>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading platform operations overview...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Vendor Verifications</CardDescription>
                <CardTitle className="text-2xl">{pendingVerifications ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Manual Payments</CardDescription>
                <CardTitle className="text-2xl">{pendingPayments ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Disputes</CardDescription>
                <CardTitle className="text-2xl">{activeDisputes ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Unverified Refund Destinations</CardDescription>
                <CardTitle className="text-2xl text-amber-600 dark:text-amber-400">
                  {unverifiedDestRefunds ?? "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Refunds</CardDescription>
                <CardTitle className="text-2xl">{pendingRefunds ?? "—"}</CardTitle>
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
                <CardDescription>
                  Verified platform revenue, commission, writer payables, and recoverable balances.
                </CardDescription>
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
        </>
      )}
    </ProfileShell>
  );
}
