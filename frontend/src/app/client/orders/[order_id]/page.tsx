"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, CheckCircle2 } from "lucide-react";

import { OrderChatPanel } from "@/components/chat/order-chat-panel";
import { ClientOrderRefundSection } from "@/components/orders/client-order-refund-section";
import { OrderReviewCard } from "@/components/reviews/order-review-card";
import { ManualPaymentPanel } from "@/components/payments/manual-payment-panel";
import { OrderStatusBadge } from "@/components/orders/order-status-badge";
import { OrderTimeline } from "@/components/orders/order-timeline";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  clientConfirmOrderCompletion,
  clientOpenDispute,
  clientRequestCancellation,
  clientRequestRevision,
  clientReviewDeadlineChange,
  clientUpdateLogistics,
  getClientOrder,
  type OrderDetail,
} from "@/lib/api/orders";

export default function ClientOrderDetailPage() {
  const params = useParams<{ order_id: string }>();
  const orderId = params.order_id;
  const [order, setOrder] = React.useState<OrderDetail | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const [revisionReason, setRevisionReason] = React.useState("");
  const [cancelReason, setCancelReason] = React.useState("");
  const [disputeReason, setDisputeReason] = React.useState("");
  const [disputeDescription, setDisputeDescription] = React.useState("");

  const [pickupAddress, setPickupAddress] = React.useState("");
  const [pickupName, setPickupName] = React.useState("");
  const [pickupPhone, setPickupPhone] = React.useState("");
  const [pickupWindow, setPickupWindow] = React.useState("");
  const [materialDesc, setMaterialDesc] = React.useState("");

  const loadOrder = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getClientOrder(orderId);
      setOrder(data);
      if (data.logistics) {
        setPickupAddress(data.logistics.pickup_address || "");
        setPickupName(data.logistics.pickup_contact_name || "");
        setPickupPhone(data.logistics.pickup_contact_phone || "");
        setPickupWindow(data.logistics.preferred_pickup_window || "");
        setMaterialDesc(data.logistics.material_description || "");
      }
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
      setFeedback(label);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <ProfileShell portal="client" pageTitle="Order Details">
      <div className="mb-2">
        <Button asChild variant="ghost" size="sm">
          <Link href="/client/orders">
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
                    Writer: {order.vendor_display_name || "Assigned writer"} ·{" "}
                    {order.service_name || "Service"} · {order.work_mode}
                  </CardDescription>
                </div>
                <OrderStatusBadge status={order.status} isOverdue={order.is_overdue} />
              </div>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-muted-foreground">Agreed Amount (Immutable)</p>
                <p className="text-lg font-semibold text-foreground">
                  {order.currency} {order.agreed_amount}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Deadline</p>
                <p className="text-sm font-medium text-foreground">
                  {new Date(order.agreed_deadline_at).toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Progress</p>
                <div className="mt-1 h-2.5 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full bg-primary transition-all"
                    style={{ width: `${order.progress_percentage}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {order.progress_percentage}% complete
                </p>
              </div>
            </CardContent>
          </Card>

          {order.status === "SUBMITTED" ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Review Submitted Work</CardTitle>
                <CardDescription>
                  Confirm completion if the work meets your requirements, or request a revision.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <Button
                  disabled={busy}
                  onClick={() =>
                    void runAction("Order marked as completed.", () =>
                      clientConfirmOrderCompletion(order.id)
                    )
                  }
                >
                  <CheckCircle2 className="mr-1.5 h-4 w-4" /> Confirm Completion
                </Button>
                <div className="space-y-2 border-t border-border pt-4">
                  <Label htmlFor="rev-reason">Request Revision</Label>
                  <Input
                    id="rev-reason"
                    value={revisionReason}
                    onChange={(e) => setRevisionReason(e.target.value)}
                    placeholder="Describe the changes needed (min 5 chars)..."
                  />
                  <Button
                    variant="outline"
                    disabled={busy || revisionReason.trim().length < 5}
                    onClick={() =>
                      void runAction("Revision requested.", async () => {
                        const res = await clientRequestRevision(order.id, revisionReason.trim());
                        setRevisionReason("");
                        return res;
                      })
                    }
                  >
                    Request Revision
                  </Button>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {order.deadline_changes.some((c) => c.status === "PENDING") ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Pending Deadline Change Requests</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {order.deadline_changes
                  .filter((c) => c.status === "PENDING")
                  .map((chg) => (
                    <div
                      key={chg.id}
                      className="flex flex-col gap-2 rounded-md border border-border p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="space-y-1 text-sm">
                        <p className="font-medium text-foreground">
                          Requested: {new Date(chg.requested_deadline_at).toLocaleString()}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Previous: {new Date(chg.previous_deadline_at).toLocaleString()}
                        </p>
                        <p className="text-xs text-muted-foreground">{chg.reason}</p>
                      </div>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          disabled={busy}
                          onClick={() =>
                            void runAction("Deadline change approved.", () =>
                              clientReviewDeadlineChange(order.id, chg.id, {
                                decision: "APPROVED",
                              })
                            )
                          }
                        >
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            void runAction("Deadline change rejected.", () =>
                              clientReviewDeadlineChange(order.id, chg.id, {
                                decision: "REJECTED",
                              })
                            )
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    </div>
                  ))}
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Physical Material Pickup & Logistics</CardTitle>
              <CardDescription>
                Status:{" "}
                <Badge variant="outline">
                  {order.logistics?.status ?? "NOT_REQUIRED"}
                </Badge>
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="pickup-name">Contact Name</Label>
                  <Input
                    id="pickup-name"
                    value={pickupName}
                    onChange={(e) => setPickupName(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="pickup-phone">Contact Phone</Label>
                  <Input
                    id="pickup-phone"
                    value={pickupPhone}
                    onChange={(e) => setPickupPhone(e.target.value)}
                  />
                </div>
              </div>
              <div className="space-y-1">
                <Label htmlFor="pickup-address">Pickup Address</Label>
                <Input
                  id="pickup-address"
                  value={pickupAddress}
                  onChange={(e) => setPickupAddress(e.target.value)}
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="pickup-window">Preferred Pickup Window</Label>
                  <Input
                    id="pickup-window"
                    value={pickupWindow}
                    onChange={(e) => setPickupWindow(e.target.value)}
                    placeholder="e.g. Tomorrow 10am - 2pm"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="material-desc">Material Description</Label>
                  <Input
                    id="material-desc"
                    value={materialDesc}
                    onChange={(e) => setMaterialDesc(e.target.value)}
                  />
                </div>
              </div>
              <Button
                variant="outline"
                disabled={
                  busy ||
                  order.status === "COMPLETED" ||
                  order.status === "CANCELLED" ||
                  pickupAddress.trim().length < 5 ||
                  pickupName.trim().length < 2 ||
                  pickupPhone.trim().length < 6 ||
                  materialDesc.trim().length < 3
                }
                onClick={() =>
                  void runAction("Pickup details saved.", () =>
                    clientUpdateLogistics(order.id, {
                      request_pickup: true,
                      pickup_address: pickupAddress.trim(),
                      pickup_contact_name: pickupName.trim(),
                      pickup_contact_phone: pickupPhone.trim(),
                      preferred_pickup_window: pickupWindow.trim() || undefined,
                      material_description: materialDesc.trim(),
                    })
                  )
                }
              >
                Save / Request Pickup
              </Button>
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

          <ManualPaymentPanel
            orderId={order.id}
            amount={order.agreed_amount}
            currency={order.currency}
            orderStatus={order.status}
            orderPaymentStatus={order.payment_status ?? "PENDING"}
            onPaymentUpdated={() => void loadOrder()}
          />

          <OrderChatPanel orderId={order.id} role="CLIENT" />

          <OrderReviewCard orderId={order.id} orderStatus={order.status} viewerRole="CLIENT" />

          {order.status !== "COMPLETED" && order.status !== "CANCELLED" ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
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
                        const res = await clientRequestCancellation(order.id, cancelReason.trim());
                        setCancelReason("");
                        return res;
                      })
                    }
                  >
                    Submit Cancellation Request
                  </Button>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Open Dispute</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Input
                    value={disputeReason}
                    onChange={(e) => setDisputeReason(e.target.value)}
                    placeholder="Short reason..."
                  />
                  <Input
                    value={disputeDescription}
                    onChange={(e) => setDisputeDescription(e.target.value)}
                    placeholder="Detailed description (min 10 chars)..."
                  />
                  <Button
                    variant="destructive"
                    disabled={
                      busy ||
                      disputeReason.trim().length < 5 ||
                      disputeDescription.trim().length < 10
                    }
                    onClick={() =>
                      void runAction("Dispute opened for admin review.", async () => {
                        const res = await clientOpenDispute(order.id, {
                          reason: disputeReason.trim(),
                          description: disputeDescription.trim(),
                        });
                        setDisputeReason("");
                        setDisputeDescription("");
                        return res;
                      })
                    }
                  >
                    Open Dispute
                  </Button>
                </CardContent>
              </Card>
            </div>
          ) : null}

          <ClientOrderRefundSection orderId={order.id} />
        </div>
      )}
    </ProfileShell>
  );
}
