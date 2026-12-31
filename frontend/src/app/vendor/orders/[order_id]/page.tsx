"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, CheckCircle2, Play, Send } from "lucide-react";

import { OrderChatPanel } from "@/components/chat/order-chat-panel";
import { OrderStatusBadge } from "@/components/orders/order-status-badge";
import { OrderTimeline } from "@/components/orders/order-timeline";
import { OrderReviewCard } from "@/components/reviews/order-review-card";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  getVendorOrder,
  vendorAddMilestone,
  vendorRequestCancellation,
  vendorRequestDeadlineChange,
  vendorRespondRevision,
  vendorStartOrder,
  vendorSubmitOrder,
  vendorToggleMilestone,
  vendorUpdateProgress,
  type OrderDetail,
} from "@/lib/api/orders";

export default function VendorOrderDetailPage() {
  const params = useParams<{ order_id: string }>();
  const orderId = params.order_id;
  const [order, setOrder] = React.useState<OrderDetail | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const [progressValue, setProgressValue] = React.useState(0);
  const [milestoneTitle, setMilestoneTitle] = React.useState("");
  const [deadlineInput, setDeadlineInput] = React.useState("");
  const [deadlineReason, setDeadlineReason] = React.useState("");
  const [cancelReason, setCancelReason] = React.useState("");

  const loadOrder = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getVendorOrder(orderId);
      setOrder(data);
      setProgressValue(data.progress_percentage);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order not found.");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  React.useEffect(() => {
    void loadOrder();
  }, [loadOrder]);

  async function runAction(label: string, fn: () => Promise<OrderDetail>) {
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await fn();
      setOrder(updated);
      setProgressValue(updated.progress_percentage);
      setFeedback(label);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <ProfileShell portal="vendor" pageTitle="Manage Order">
      <div className="mb-2">
        <Button asChild variant="ghost" size="sm">
          <Link href="/vendor/orders">
            <ArrowLeft className="mr-1 h-4 w-4" /> Back to Orders
          </Link>
        </Button>
      </div>

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : !order ? (
        <Card>
          <CardContent className="p-6 text-sm text-destructive">
            {error || "Order not found."}
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          {error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          ) : null}
          {feedback ? (
            <div className="rounded-md border border-primary/40 bg-primary/10 p-3 text-sm text-foreground">
              {feedback}
            </div>
          ) : null}

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-mono text-xs text-muted-foreground">{order.order_number}</p>
                  <CardTitle className="mt-1">{order.title}</CardTitle>
                  <CardDescription>
                    Client: {order.client_display_name || "Client"} · {order.work_mode}
                  </CardDescription>
                </div>
                <OrderStatusBadge status={order.status} isOverdue={order.is_overdue} />
              </div>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-muted-foreground">Expected Earnings (Immutable)</p>
                <p className="text-lg font-semibold text-foreground">
                  {order.currency} {order.writer_expected_earnings ?? order.agreed_amount}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Agreed Deadline</p>
                <p className="text-sm font-medium text-foreground">
                  {new Date(order.agreed_deadline_at).toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Progress / Payment Status</p>
                <p className="text-sm font-medium text-foreground">
                  {order.progress_percentage}% ·{" "}
                  <Badge variant={order.payment_status === "SUCCEEDED" ? "default" : "outline"}>
                    {order.payment_status === "SUCCEEDED"
                      ? "Payment Verified"
                      : order.payment_status === "SUBMITTED"
                        ? "Payment Submitted"
                        : order.payment_status === "UNDER_REVIEW"
                          ? "Under Admin Verification"
                          : order.payment_status === "REJECTED"
                            ? "Payment Rejected"
                            : "Awaiting Client Payment"}
                  </Badge>
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Work Controls</CardTitle>
              <CardDescription>
                Update progress, start work, respond to revisions, or submit completed work.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {order.status === "CONFIRMED" || order.status === "MATERIAL_RECEIVED" ? (
                  <Button
                    disabled={busy}
                    onClick={() =>
                      void runAction("Order moved to In Progress.", () =>
                        vendorStartOrder(order.id)
                      )
                    }
                  >
                    <Play className="mr-1.5 h-4 w-4" /> Start Work
                  </Button>
                ) : null}

                {order.status === "REVISION_REQUESTED" ? (
                  <Button
                    disabled={busy}
                    onClick={() =>
                      void runAction("Revision acknowledged and work resumed.", () =>
                        vendorRespondRevision(order.id)
                      )
                    }
                  >
                    <Play className="mr-1.5 h-4 w-4" /> Resume Revision Work
                  </Button>
                ) : null}

                {order.status === "IN_PROGRESS" || order.status === "REVISION_REQUESTED" ? (
                  <Button
                    variant="secondary"
                    disabled={busy}
                    onClick={() =>
                      void runAction("Work submitted for client review.", () =>
                        vendorSubmitOrder(order.id)
                      )
                    }
                  >
                    <Send className="mr-1.5 h-4 w-4" /> Mark as Submitted
                  </Button>
                ) : null}
              </div>

              {order.status === "IN_PROGRESS" || order.status === "REVISION_REQUESTED" ? (
                <div className="flex flex-col gap-2 border-t border-border pt-4 sm:flex-row sm:items-end">
                  <div className="flex-1 space-y-1">
                    <Label htmlFor="progress-input">Progress Percentage (0–100)</Label>
                    <Input
                      id="progress-input"
                      type="number"
                      min={0}
                      max={100}
                      value={progressValue}
                      onChange={(e) => setProgressValue(Number(e.target.value))}
                    />
                  </div>
                  <Button
                    variant="outline"
                    disabled={busy}
                    onClick={() =>
                      void runAction("Progress updated.", () =>
                        vendorUpdateProgress(order.id, progressValue)
                      )
                    }
                  >
                    Save Progress
                  </Button>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Milestones</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {order.milestones.length === 0 ? (
                <p className="text-sm text-muted-foreground">No milestones added yet.</p>
              ) : (
                order.milestones.map((m) => (
                  <div
                    key={m.id}
                    className="flex items-center justify-between rounded-md border border-border p-3"
                  >
                    <div className="flex items-center gap-2">
                      <CheckCircle2
                        className={`h-4 w-4 ${m.is_completed ? "text-primary" : "text-muted-foreground"}`}
                      />
                      <span
                        className={`text-sm ${m.is_completed ? "line-through text-muted-foreground" : "text-foreground"}`}
                      >
                        {m.title}
                      </span>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy}
                      onClick={() =>
                        void runAction("Milestone updated.", () =>
                          vendorToggleMilestone(order.id, m.id, !m.is_completed)
                        )
                      }
                    >
                      {m.is_completed ? "Reopen" : "Complete"}
                    </Button>
                  </div>
                ))
              )}
              {order.status !== "COMPLETED" && order.status !== "CANCELLED" ? (
                <div className="flex gap-2 pt-2">
                  <Input
                    value={milestoneTitle}
                    onChange={(e) => setMilestoneTitle(e.target.value)}
                    placeholder="Add a milestone..."
                  />
                  <Button
                    variant="outline"
                    disabled={busy || milestoneTitle.trim().length < 2}
                    onClick={() =>
                      void runAction("Milestone added.", async () => {
                        const res = await vendorAddMilestone(order.id, {
                          title: milestoneTitle.trim(),
                          sort_order: order.milestones.length + 1,
                        });
                        setMilestoneTitle("");
                        return res;
                      })
                    }
                  >
                    Add
                  </Button>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Logistics</CardTitle>
              <CardDescription>
                Status: <Badge variant="outline">{order.logistics?.status ?? "NOT_REQUIRED"}</Badge>
              </CardDescription>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              {order.logistics?.pickup_address ? (
                <div className="space-y-1 text-foreground">
                  <p>Address: {order.logistics.pickup_address}</p>
                  <p>
                    Contact: {order.logistics.pickup_contact_name} (
                    {order.logistics.pickup_contact_phone})
                  </p>
                </div>
              ) : (
                <p>
                  Client pickup contact details remain protected until physical handling is
                  scheduled.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Order Timeline</CardTitle>
            </CardHeader>
            <CardContent>
              <OrderTimeline history={order.status_history} />
            </CardContent>
          </Card>

          <OrderChatPanel orderId={order.id} role="VENDOR" />

          {order.status !== "COMPLETED" && order.status !== "CANCELLED" ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Request Deadline Extension</CardTitle>
                  <CardDescription>
                    Requires client or admin approval. Agreed deadline is never silently changed.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Input
                    type="datetime-local"
                    value={deadlineInput}
                    onChange={(e) => setDeadlineInput(e.target.value)}
                  />
                  <Input
                    value={deadlineReason}
                    onChange={(e) => setDeadlineReason(e.target.value)}
                    placeholder="Reason for deadline extension..."
                  />
                  <Button
                    variant="outline"
                    disabled={busy || !deadlineInput || deadlineReason.trim().length < 5}
                    onClick={() =>
                      void runAction("Deadline change request submitted.", async () => {
                        const res = await vendorRequestDeadlineChange(order.id, {
                          requested_deadline_at: new Date(deadlineInput).toISOString(),
                          reason: deadlineReason.trim(),
                        });
                        setDeadlineReason("");
                        return res;
                      })
                    }
                  >
                    Submit Request
                  </Button>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Request Cancellation</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Input
                    value={cancelReason}
                    onChange={(e) => setCancelReason(e.target.value)}
                    placeholder="Reason for cancellation request..."
                  />
                  <Button
                    variant="outline"
                    disabled={busy || cancelReason.trim().length < 5}
                    onClick={() =>
                      void runAction("Cancellation request submitted.", async () => {
                        const res = await vendorRequestCancellation(order.id, cancelReason.trim());
                        setCancelReason("");
                        return res;
                      })
                    }
                  >
                    Request Cancellation
                  </Button>
                </CardContent>
              </Card>
            </div>
          ) : null}

          <OrderReviewCard orderId={order.id} orderStatus={order.status} viewerRole="VENDOR" />
        </div>
      )}
    </ProfileShell>
  );
}
