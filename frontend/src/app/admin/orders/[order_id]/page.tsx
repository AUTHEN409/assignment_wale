"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Lock } from "lucide-react";

import { OrderChatPanel } from "@/components/chat/order-chat-panel";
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
  adminAddInternalNote,
  adminChangeOrderStatus,
  adminResolveDispute,
  adminReviewCancellation,
  adminUpdateLogistics,
  getAdminOrder,
  type AdminOrderDetail,
  type LogisticsStatus,
  type OrderStatus,
} from "@/lib/api/orders";

const ORDER_STATUSES: OrderStatus[] = [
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

const LOGISTICS_STATUSES: LogisticsStatus[] = [
  "NOT_REQUIRED",
  "REQUESTED",
  "SCHEDULED",
  "PICKED_UP",
  "IN_TRANSIT",
  "RECEIVED_BY_WRITER",
  "RETURN_REQUESTED",
  "RETURN_SCHEDULED",
  "RETURN_IN_TRANSIT",
  "DELIVERED",
  "FAILED",
  "CANCELLED",
];

export default function AdminOrderDetailPage() {
  const params = useParams<{ order_id: string }>();
  const orderId = params.order_id;
  const [order, setOrder] = React.useState<AdminOrderDetail | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const [newStatus, setNewStatus] = React.useState<OrderStatus>("IN_PROGRESS");
  const [statusReason, setStatusReason] = React.useState("");
  const [internalNote, setInternalNote] = React.useState("");

  const [logisticsStatus, setLogisticsStatus] = React.useState<LogisticsStatus>("REQUESTED");
  const [handlerName, setHandlerName] = React.useState("");
  const [handlerContact, setHandlerContact] = React.useState("");
  const [logisticsNotes, setLogisticsNotes] = React.useState("");

  const [disputeSummary, setDisputeSummary] = React.useState("");
  const [disputeAdminNotes, setDisputeAdminNotes] = React.useState("");

  const loadOrder = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getAdminOrder(orderId);
      setOrder(data);
      setNewStatus(data.status);
      if (data.logistics) {
        setLogisticsStatus(data.logistics.status);
        setHandlerName(data.logistics.assigned_handler_name || "");
        setHandlerContact(data.logistics.assigned_handler_contact || "");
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

  async function runAction(label: string, fn: () => Promise<AdminOrderDetail>) {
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
    <ProfileShell portal="admin" pageTitle="Inspect Order">
      <div className="mb-2">
        <Button asChild variant="ghost" size="sm">
          <Link href="/admin/orders">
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
                    Client: {order.client_display_name || "Client"} · Writer:{" "}
                    {order.vendor_display_name || "Writer"} · {order.work_mode}
                  </CardDescription>
                </div>
                <OrderStatusBadge status={order.status} isOverdue={order.is_overdue} />
              </div>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-muted-foreground">Agreed Total / Commission</p>
                <p className="text-sm font-semibold text-foreground">
                  {order.currency} {order.agreed_amount} / {order.currency}{" "}
                  {order.platform_commission_amount}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Writer Earnings</p>
                <p className="text-sm font-semibold text-foreground">
                  {order.currency} {order.writer_expected_earnings}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Deadline</p>
                <p className="text-sm font-medium text-foreground">
                  {new Date(order.agreed_deadline_at).toLocaleString()}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Admin Status Intervention</CardTitle>
              <CardDescription>
                Every manual override requires a mandatory audit reason.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <select
                  aria-label="New order status"
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value as OrderStatus)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
                >
                  {ORDER_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
                <Input
                  className="sm:col-span-2"
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder="Mandatory audit reason (min 5 chars)..."
                />
              </div>
              <Button
                disabled={busy || statusReason.trim().length < 5}
                onClick={() =>
                  void runAction("Order status updated.", async () => {
                    const res = await adminChangeOrderStatus(order.id, {
                      new_status: newStatus,
                      reason: statusReason.trim(),
                    });
                    setStatusReason("");
                    return res;
                  })
                }
              >
                Apply Status Change
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Physical Logistics Coordination</CardTitle>
              <CardDescription>
                Current status:{" "}
                <Badge variant="outline">{order.logistics?.status ?? "NOT_REQUIRED"}</Badge>
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {order.logistics?.pickup_address ? (
                <div className="rounded-md bg-muted/50 p-3 text-xs text-foreground">
                  <p>Pickup: {order.logistics.pickup_address}</p>
                  <p>
                    Contact: {order.logistics.pickup_contact_name} (
                    {order.logistics.pickup_contact_phone})
                  </p>
                </div>
              ) : null}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <select
                  aria-label="Logistics status"
                  value={logisticsStatus}
                  onChange={(e) => setLogisticsStatus(e.target.value as LogisticsStatus)}
                  className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
                >
                  {LOGISTICS_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
                <Input
                  value={handlerName}
                  onChange={(e) => setHandlerName(e.target.value)}
                  placeholder="Assigned handler name"
                />
                <Input
                  value={handlerContact}
                  onChange={(e) => setHandlerContact(e.target.value)}
                  placeholder="Handler contact"
                />
              </div>
              <Input
                value={logisticsNotes}
                onChange={(e) => setLogisticsNotes(e.target.value)}
                placeholder="Logistics update notes..."
              />
              <Button
                variant="outline"
                disabled={busy}
                onClick={() =>
                  void runAction("Logistics updated.", async () => {
                    const res = await adminUpdateLogistics(order.id, {
                      status: logisticsStatus,
                      assigned_handler_name: handlerName.trim() || undefined,
                      assigned_handler_contact: handlerContact.trim() || undefined,
                      notes: logisticsNotes.trim() || undefined,
                    });
                    setLogisticsNotes("");
                    return res;
                  })
                }
              >
                Update Logistics
              </Button>
            </CardContent>
          </Card>

          {order.cancellation_requests.some((c) => c.status === "PENDING") ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Pending Cancellation Requests</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {order.cancellation_requests
                  .filter((c) => c.status === "PENDING")
                  .map((req) => (
                    <div
                      key={req.id}
                      className="flex flex-col gap-2 rounded-md border border-border p-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="text-sm">
                        <p className="font-medium text-foreground">
                          Requested by {req.actor_role}
                        </p>
                        <p className="text-xs text-muted-foreground">{req.reason}</p>
                      </div>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="destructive"
                          disabled={busy}
                          onClick={() =>
                            void runAction("Cancellation approved.", () =>
                              adminReviewCancellation(order.id, req.id, {
                                decision: "APPROVED",
                                review_reason: "Approved by admin.",
                              })
                            )
                          }
                        >
                          Approve Cancel
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            void runAction("Cancellation rejected.", () =>
                              adminReviewCancellation(order.id, req.id, {
                                decision: "REJECTED",
                                review_reason: "Rejected by admin.",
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

          {order.disputes.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Disputes</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {order.disputes.map((d) => (
                  <div key={d.id} className="space-y-2 rounded-md border border-border p-3">
                    <div className="flex items-center justify-between">
                      <p className="font-medium text-foreground">{d.reason}</p>
                      <Badge variant="outline">{d.status}</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">{d.description}</p>
                    {d.admin_notes ? (
                      <p className="text-xs text-amber-600 dark:text-amber-400">
                        Admin note: {d.admin_notes}
                      </p>
                    ) : null}
                    {d.status !== "RESOLVED" && d.status !== "CLOSED" ? (
                      <div className="space-y-2 pt-2">
                        <Input
                          value={disputeSummary}
                          onChange={(e) => setDisputeSummary(e.target.value)}
                          placeholder="Resolution summary (visible to client & writer)..."
                        />
                        <Input
                          value={disputeAdminNotes}
                          onChange={(e) => setDisputeAdminNotes(e.target.value)}
                          placeholder="Private admin-only note (optional)..."
                        />
                        <Button
                          size="sm"
                          disabled={busy || disputeSummary.trim().length < 5}
                          onClick={() =>
                            void runAction("Dispute resolved.", async () => {
                              const res = await adminResolveDispute(order.id, d.id, {
                                status: "RESOLVED",
                                resolution_summary: disputeSummary.trim(),
                                admin_notes: disputeAdminNotes.trim() || undefined,
                                restore_order_status: "IN_PROGRESS",
                              });
                              setDisputeSummary("");
                              setDisputeAdminNotes("");
                              return res;
                            })
                          }
                        >
                          Resolve & Restore In Progress
                        </Button>
                      </div>
                    ) : null}
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}

          <OrderChatPanel orderId={order.id} role="ADMIN" />

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Lock className="h-4 w-4" /> Internal Admin Notes (Private)
              </CardTitle>
              <CardDescription>
                Strictly visible to admins. Never exposed to clients or vendors.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Label htmlFor="admin-note-input" className="sr-only">
                  Internal note
                </Label>
                <Input
                  id="admin-note-input"
                  value={internalNote}
                  onChange={(e) => setInternalNote(e.target.value)}
                  placeholder="Add an internal operational note..."
                />
                <Button
                  disabled={busy || internalNote.trim().length < 2}
                  onClick={() =>
                    void runAction("Internal note added.", async () => {
                      const res = await adminAddInternalNote(order.id, internalNote.trim());
                      setInternalNote("");
                      return res;
                    })
                  }
                >
                  Add Note
                </Button>
              </div>
              {order.internal_notes.length === 0 ? (
                <p className="text-sm text-muted-foreground">No internal notes recorded.</p>
              ) : (
                <ul className="space-y-2">
                  {order.internal_notes.map((n) => (
                    <li key={n.id} className="rounded-md bg-muted/50 p-3 text-sm text-foreground">
                      <p>{n.note}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {new Date(n.created_at).toLocaleString()}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Immutable Order Timeline</CardTitle>
            </CardHeader>
            <CardContent>
              <OrderTimeline history={order.status_history} />
            </CardContent>
          </Card>
        </div>
      )}
    </ProfileShell>
  );
}
