"use client";

import * as React from "react";
import Link from "next/link";
import { Package, Search } from "lucide-react";

import { OrderStatusBadge } from "@/components/orders/order-status-badge";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { listClientOrders, type OrderSummary } from "@/lib/api/orders";

const STATUS_OPTIONS = [
  "",
  "CONFIRMED",
  "AWAITING_MATERIAL",
  "MATERIAL_PICKUP_SCHEDULED",
  "MATERIAL_IN_TRANSIT",
  "MATERIAL_RECEIVED",
  "IN_PROGRESS",
  "SUBMITTED",
  "REVISION_REQUESTED",
  "COMPLETED",
  "CANCEL_REQUESTED",
  "CANCELLED",
  "DISPUTED",
];

export default function ClientOrdersPage() {
  const [orders, setOrders] = React.useState<OrderSummary[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [statusFilter, setStatusFilter] = React.useState("");
  const [search, setSearch] = React.useState("");

  const loadOrders = React.useCallback(async (status: string, q: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await listClientOrders({
        status: status || undefined,
        search: q || undefined,
      });
      setOrders(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load orders.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadOrders(statusFilter, search);
  }, [loadOrders, statusFilter, search]);

  return (
    <ProfileShell portal="client" pageTitle="My Orders">
      <Card>
        <CardHeader>
          <CardTitle>Order Dashboard</CardTitle>
          <CardDescription>
            Track orders created from your accepted quotations, progress updates, deadlines, and
            physical material pickup status.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by order number or title..."
                className="pl-9"
              />
            </div>
            <select
              aria-label="Filter by order status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
            >
              <option value="">All Statuses</option>
              {STATUS_OPTIONS.filter(Boolean).map((st) => (
                <option key={st} value={st}>
                  {st.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </div>

          {error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          ) : null}

          {loading ? (
            <div className="space-y-3">
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-24 w-full" />
            </div>
          ) : orders.length === 0 ? (
            <EmptyState
              icon={Package}
              title="No orders yet"
              description="Accept a quotation from a writer to automatically create your first order."
            />
          ) : (
            <div className="space-y-3">
              {orders.map((order) => (
                <div
                  key={order.id}
                  className="flex flex-col gap-3 rounded-lg border border-border p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-muted-foreground">
                        {order.order_number}
                      </span>
                      <OrderStatusBadge status={order.status} isOverdue={order.is_overdue} />
                    </div>
                    <h3 className="font-semibold text-foreground">{order.title}</h3>
                    <p className="text-xs text-muted-foreground">
                      Writer: {order.vendor_display_name || "Assigned writer"} ·{" "}
                      {order.service_name || "Service"} · Due{" "}
                      {new Date(order.agreed_deadline_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="text-right">
                      <p className="text-sm font-semibold text-foreground">
                        {order.currency} {order.agreed_amount}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {order.progress_percentage}% complete
                      </p>
                    </div>
                    <Button asChild size="sm">
                      <Link href={`/client/orders/${order.id}`}>View</Link>
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
