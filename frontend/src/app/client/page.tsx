"use client";

import * as React from "react";
import Link from "next/link";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiRequest } from "@/lib/api/client";
import { fetchNotifications, type NotificationItem } from "@/lib/api/notifications";

interface OrderLite {
  id: string;
  order_number: string;
  title: string;
  status: string;
  payment_status: string;
}

interface QuoteLite {
  id: string;
  title: string;
  status: string;
}

interface PaymentLite {
  id: string;
  status: string;
}

function getErrMsg(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

export default function ClientPortalPage() {
  const [orders, setOrders] = React.useState<OrderLite[] | null>(null);
  const [quotes, setQuotes] = React.useState<QuoteLite[] | null>(null);
  const [payments, setPayments] = React.useState<PaymentLite[] | null>(null);
  const [notifications, setNotifications] = React.useState<NotificationItem[] | null>(null);
  const [unreadCount, setUnreadCount] = React.useState<number | null>(null);
  const [widgetErrors, setWidgetErrors] = React.useState<string[]>([]);
  const [ordersError, setOrdersError] = React.useState<string | null>(null);
  const [activityError, setActivityError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      const [oRes, qRes, pRes, nRes] = await Promise.allSettled([
        apiRequest<{ items?: OrderLite[] } | OrderLite[]>("/client/orders"),
        apiRequest<QuoteLite[]>("/client/quotations"),
        apiRequest<{ items?: PaymentLite[] } | PaymentLite[]>("/client/payments"),
        fetchNotifications(1, 5, false),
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

      if (qRes.status === "fulfilled") {
        setQuotes(Array.isArray(qRes.value) ? qRes.value : []);
      } else {
        setQuotes(null);
        errors.push(`Quotations: ${getErrMsg(qRes.reason, "Failed to load quotations.")}`);
      }

      if (pRes.status === "fulfilled") {
        setPayments(Array.isArray(pRes.value) ? pRes.value : (pRes.value.items ?? []));
      } else {
        setPayments(null);
        errors.push(`Payments: ${getErrMsg(pRes.reason, "Failed to load payments.")}`);
      }

      if (nRes.status === "fulfilled") {
        setNotifications(nRes.value.items);
        setUnreadCount(nRes.value.unread_count);
        setActivityError(null);
      } else {
        setNotifications(null);
        setUnreadCount(null);
        const msg = getErrMsg(nRes.reason, "Failed to load notifications.");
        setActivityError(msg);
        errors.push(`Notifications: ${msg}`);
      }

      setWidgetErrors(errors);
      setLoading(false);
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  const activeOrders =
    orders === null
      ? null
      : orders.filter((o) => !["COMPLETED", "CANCELLED"].includes(o.status)).length;
  const pendingQuotes =
    quotes === null
      ? null
      : quotes.filter((q) => ["REQUESTED", "QUOTED"].includes(q.status)).length;
  const pendingPayments =
    payments === null
      ? null
      : payments.filter((p) => ["PENDING", "SUBMITTED", "UNDER_REVIEW"].includes(p.status)).length;

  return (
    <ProfileShell portal="client" pageTitle="Client Dashboard">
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
          <Link href="/writers">Find Writers in Indore</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/client/quotations/new">Request a Quotation</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/client/orders">My Orders</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/client/payments">Manual Payments</Link>
        </Button>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading dashboard overview...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Orders</CardDescription>
                <CardTitle className="text-2xl">{activeOrders ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Quotations</CardDescription>
                <CardTitle className="text-2xl">{pendingQuotes ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Payments</CardDescription>
                <CardTitle className="text-2xl">{pendingPayments ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Unread Notifications</CardDescription>
                <CardTitle className="text-2xl">{unreadCount ?? "—"}</CardTitle>
              </CardHeader>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Recent Orders</CardTitle>
                <CardDescription>Latest assignments and current status.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {ordersError ? (
                  <p className="text-sm text-destructive">{ordersError}</p>
                ) : !orders || orders.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No orders yet. Find a writer to start your first request.
                  </p>
                ) : (
                  orders.slice(0, 5).map((o) => (
                    <Link
                      key={o.id}
                      href={`/client/orders/${o.id}`}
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

            <Card>
              <CardHeader>
                <CardTitle>Recent Activity</CardTitle>
                <CardDescription>Latest updates on your requests and orders.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {activityError ? (
                  <p className="text-sm text-destructive">{activityError}</p>
                ) : !notifications || notifications.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No recent activity yet.</p>
                ) : (
                  notifications.map((n) => (
                    <div key={n.id} className="rounded-md border p-3 text-sm">
                      <p className="font-medium">{n.title}</p>
                      <p className="text-xs text-muted-foreground">{n.body}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </ProfileShell>
  );
}
