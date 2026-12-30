"use client";

import * as React from "react";
import Link from "next/link";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchVendorEarnings, type WriterEarningsSummary } from "@/lib/api/accounting";
import { apiRequest } from "@/lib/api/client";

interface VendorOrderLite {
  id: string;
  order_number: string;
  title: string;
  status: string;
}

interface CapacityLite {
  active_order_count: number;
  max_capacity: number;
}

interface VendorQuoteLite {
  id: string;
  status: string;
}

function getErrMsg(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

export default function VendorPortalPage() {
  const [orders, setOrders] = React.useState<VendorOrderLite[] | null>(null);
  const [capacity, setCapacity] = React.useState<CapacityLite | null>(null);
  const [quotes, setQuotes] = React.useState<VendorQuoteLite[] | null>(null);
  const [earnings, setEarnings] = React.useState<WriterEarningsSummary | null>(null);
  const [widgetErrors, setWidgetErrors] = React.useState<string[]>([]);
  const [ordersError, setOrdersError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      const [oRes, cRes, qRes, eRes] = await Promise.allSettled([
        apiRequest<{ items?: VendorOrderLite[] } | VendorOrderLite[]>("/vendor/orders"),
        apiRequest<CapacityLite>("/vendor/orders/capacity"),
        apiRequest<VendorQuoteLite[]>("/vendor/quotations"),
        fetchVendorEarnings(),
      ]);
      if (!active) return;

      const errors: string[] = [];

      if (oRes.status === "fulfilled") {
        setOrders(Array.isArray(oRes.value) ? oRes.value : (oRes.value.items ?? []));
        setOrdersError(null);
      } else {
        setOrders(null);
        const msg = getErrMsg(oRes.reason, "Failed to load orders.");
        setOrdersError(msg);
        errors.push(`Orders: ${msg}`);
      }

      if (cRes.status === "fulfilled") {
        setCapacity(cRes.value);
      } else {
        setCapacity(null);
        errors.push(`Capacity: ${getErrMsg(cRes.reason, "Failed to load capacity.")}`);
      }

      if (qRes.status === "fulfilled") {
        setQuotes(Array.isArray(qRes.value) ? qRes.value : []);
      } else {
        setQuotes(null);
        errors.push(`Quotations: ${getErrMsg(qRes.reason, "Failed to load quotations.")}`);
      }

      if (eRes.status === "fulfilled") {
        setEarnings(eRes.value);
      } else {
        setEarnings(null);
        errors.push(`Earnings: ${getErrMsg(eRes.reason, "Failed to load earnings.")}`);
      }

      setWidgetErrors(errors);
      setLoading(false);
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  const pendingQuotes =
    quotes === null ? null : quotes.filter((q) => q.status === "REQUESTED").length;
  const recoverable =
    earnings === null ? null : Number(earnings.outstanding_recoverable_balance);

  return (
    <ProfileShell portal="vendor" pageTitle="Writer Dashboard">
      {widgetErrors.length > 0 ? (
        <div
          role="alert"
          className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200"
        >
          <p className="font-medium">Some dashboard widgets could not be loaded:</p>
          <ul className="mt-1 list-disc pl-5 text-xs">
            {widgetErrors.map((msg) => (
              <li key={msg}>{msg}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link href="/vendor/orders">Manage Orders</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/vendor/quotations">Quotation Requests</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/vendor/earnings">Earnings &amp; Payouts</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/vendor/profile/verification">Verification</Link>
        </Button>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading writer dashboard...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Capacity</CardDescription>
                <CardTitle className="text-2xl">
                  {capacity ? `${capacity.active_order_count}/${capacity.max_capacity}` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Quotation Requests</CardDescription>
                <CardTitle className="text-2xl">{pendingQuotes ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Available Payout Balance</CardDescription>
                <CardTitle className="text-2xl text-emerald-600 dark:text-emerald-400">
                  {earnings
                    ? `INR ${Number(earnings.available_payout_balance).toFixed(2)}`
                    : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Outstanding Recoverable</CardDescription>
                <CardTitle className="text-2xl text-amber-600 dark:text-amber-400">
                  {recoverable !== null ? `INR ${recoverable.toFixed(2)}` : "—"}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {recoverable !== null && recoverable > 0 ? (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200">
              Outstanding recoverable refund balance of{" "}
              <strong>INR {recoverable.toFixed(2)}</strong> will automatically be offset from
              your future completed order earnings.{" "}
              <Link href="/vendor/earnings" className="underline">
                View recovery history
              </Link>
              .
            </div>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Recent Orders</CardTitle>
              <CardDescription>Assigned orders currently tracked under your profile.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {ordersError ? (
                <p className="text-sm text-destructive">{ordersError}</p>
              ) : !orders || orders.length === 0 ? (
                <p className="text-sm text-muted-foreground">No orders assigned yet.</p>
              ) : (
                orders.slice(0, 6).map((o) => (
                  <Link
                    key={o.id}
                    href={`/vendor/orders/${o.id}`}
                    className="flex items-center justify-between rounded-md border p-3 text-sm hover:bg-accent"
                  >
                    <div>
                      <p className="font-medium">{o.title}</p>
                      <p className="font-mono text-xs text-muted-foreground">{o.order_number}</p>
                    </div>
                    <Badge variant="outline">{o.status}</Badge>
                  </Link>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </ProfileShell>
  );
}
