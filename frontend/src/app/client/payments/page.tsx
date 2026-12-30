"use client";

import * as React from "react";
import Link from "next/link";
import { Landmark } from "lucide-react";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import {
  listClientPayments,
  PAYMENT_STATUS_LABELS,
  type ManualPaymentRecord,
} from "@/lib/api/manual-payments";

export default function ClientPaymentsPage() {
  const [items, setItems] = React.useState<ManualPaymentRecord[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    void (async () => {
      try {
        const res = await listClientPayments();
        setItems(res.items);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load payment history.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <ProfileShell portal="client" pageTitle="Payment History">
      <Card>
        <CardHeader>
          <CardTitle>Manual Payment Submissions</CardTitle>
          <CardDescription>
            Track your UPI, bank transfer, and cash payment submissions and admin verification
            status.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          ) : null}

          {loading ? (
            <Skeleton className="h-28 w-full" />
          ) : items.length === 0 ? (
            <EmptyState
              icon={Landmark}
              title="No payment submissions yet"
              description="Open an active order to view payment instructions and submit your manual transfer details."
            />
          ) : (
            <div className="space-y-3">
              {items.map((p) => (
                <div
                  key={p.id}
                  className="flex flex-col gap-2 rounded-lg border border-border p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-muted-foreground">
                        {p.order_number || p.order_id.slice(0, 8)}
                      </span>
                      <Badge
                        variant={
                          p.status === "SUCCEEDED"
                            ? "default"
                            : p.status === "REJECTED"
                              ? "destructive"
                              : "outline"
                        }
                      >
                        {PAYMENT_STATUS_LABELS[p.status] ?? p.status}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {p.payment_method.replaceAll("_", " ")} · Ref:{" "}
                      {p.transaction_reference || "Cash"} ·{" "}
                      {new Date(p.submitted_at).toLocaleString()}
                    </p>
                    {p.rejection_reason ? (
                      <p className="text-xs text-destructive">Reason: {p.rejection_reason}</p>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-3">
                    <p className="text-sm font-semibold text-foreground">
                      {p.currency} {p.amount}
                    </p>
                    <Button asChild size="sm" variant="outline">
                      <Link href={`/client/orders/${p.order_id}`}>Order</Link>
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
