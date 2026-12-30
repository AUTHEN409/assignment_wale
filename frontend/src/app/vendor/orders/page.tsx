"use client";

import * as React from "react";
import Link from "next/link";
import { Package, Search } from "lucide-react";

import { OrderStatusBadge } from "@/components/orders/order-status-badge";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  getVendorCapacity,
  listVendorOrders,
  type OrderSummary,
  type WriterCapacity,
} from "@/lib/api/orders";

const STATUS_OPTIONS = [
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

export default function VendorOrdersPage() {
  const [orders, setOrders] = React.useState<OrderSummary[]>([]);
  const [capacity, setCapacity] = React.useState<WriterCapacity | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [statusFilter, setStatusFilter] = React.useState("");
  const [search, setSearch] = React.useState("");

  const loadOrders = React.useCallback(async (status: string, q: string) => {
    setLoading(true);
    setError(null);
    try {
      const [res, cap] = await Promise.all([
        listVendorOrders({
          status: status || undefined,
          search: q || undefined,
        }),
        getVendorCapacity(),
      ]);
      setOrders(res.items);
      setCapacity(cap);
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
    <ProfileShell portal="vendor" pageTitle="Assigned Orders">
      {capacity ? (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Active Orders</CardDescription>
                <CardTitle className="text-2xl">
                  {capacity.active_order_count} / {capacity.max_capacity}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Available Slots</CardDescription>
                <CardTitle className="text-2xl">{capacity.available_slots}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Overdue Orders</CardDescription>
                <CardTitle
                  className={`text-2xl ${capacity.overdue_order_count > 0 ? "text-destructive" : ""}`}
                >
                  {capacity.overdue_order_count}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Marketplace Status</CardDescription>
                <div className="pt-1">
                  <Badge
                    variant={
                      capacity.availability_label === "AVAILABLE"
                        ? "default"
                        : capacity.availability_label === "LIMITED_AVAILABILITY"
                          ? "secondary"
                          : "destructive"
                    }
                  >
                    {capacity.availability_label === "AVAILABLE"
                      ? "Available"
                      : capacity.availability_label === "LIMITED_AVAILABILITY"
                        ? "Limited Availability"
                        : "Currently Unavailable"}
                  </Badge>
                </div>
              </CardHeader>
            </Card>
          </div>
          {!capacity.can_accept_order && capacity.rejection_reason ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {capacity.rejection_reason}
            </div>
          ) : null}
          {capacity.upcoming_deadlines.length > 0 ? (
            <p className="text-xs text-muted-foreground">
              Next upcoming deadline:{" "}
              <span className="font-medium text-foreground">
                {new Date(capacity.upcoming_deadlines[0] ?? "").toLocaleString()}
              </span>
            </p>
          ) : null}
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Vendor Order Queue</CardTitle>
          <CardDescription>
            Manage your assigned orders, update progress milestones, submit completed work, and
            request deadline adjustments.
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
              {STATUS_OPTIONS.map((st) => (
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
              title="No assigned orders"
              description="Orders appear here automatically once a client accepts one of your quotations."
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
                      Client: {order.client_display_name || "Client"} · {order.work_mode} · Due{" "}
                      {new Date(order.agreed_deadline_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="text-right">
                      <p className="text-sm font-semibold text-foreground">
                        {order.currency} {order.writer_expected_earnings ?? order.agreed_amount}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {order.progress_percentage}% complete
                      </p>
                    </div>
                    <Button asChild size="sm">
                      <Link href={`/vendor/orders/${order.id}`}>Manage</Link>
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
