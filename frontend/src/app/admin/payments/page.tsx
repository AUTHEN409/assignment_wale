"use client";

import * as React from "react";
import Link from "next/link";
import { Download, Landmark, Search } from "lucide-react";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  adminApprovePayment,
  adminGetPaymentSettings,
  adminListPayments,
  adminMarkPaymentUnderReview,
  adminRejectPayment,
  adminUpdatePaymentSettings,
  getPaymentProofDownloadUrl,
  PAYMENT_STATUS_LABELS,
  type ManualPaymentMethod,
  type ManualPaymentRecord,
} from "@/lib/api/manual-payments";

export default function AdminPaymentsPage() {
  const [items, setItems] = React.useState<ManualPaymentRecord[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const [statusFilter, setStatusFilter] = React.useState("");
  const [search, setSearch] = React.useState("");
  const [rejectReasons, setRejectReasons] = React.useState<Record<string, string>>({});

  // Admin payment instructions form (never prefilled with fake bank details)
  const [isEnabled, setIsEnabled] = React.useState(false);
  const [upiId, setUpiId] = React.useState("");
  const [upiName, setUpiName] = React.useState("");
  const [bankHolder, setBankHolder] = React.useState("");
  const [bankName, setBankName] = React.useState("");
  const [bankAcc, setBankAcc] = React.useState("");
  const [bankIfsc, setBankIfsc] = React.useState("");
  const [instructions, setInstructions] = React.useState("");
  const [acceptedMethods, setAcceptedMethods] = React.useState<ManualPaymentMethod[]>([
    "UPI",
    "BANK_TRANSFER",
  ]);

  const loadAll = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [payRes, setRes] = await Promise.all([
        adminListPayments({ status: statusFilter || undefined, search: search || undefined }),
        adminGetPaymentSettings(),
      ]);
      setItems(payRes.items);
      setIsEnabled(setRes.is_enabled);
      setUpiId(setRes.upi_id || "");
      setUpiName(setRes.upi_display_name || "");
      setBankHolder(setRes.bank_account_holder || "");
      setBankName(setRes.bank_name || "");
      setBankAcc(setRes.bank_account_number || "");
      setBankIfsc(setRes.bank_ifsc || "");
      setInstructions(setRes.instructions || "");
      setAcceptedMethods(
        setRes.accepted_methods.length > 0 ? setRes.accepted_methods : ["UPI", "BANK_TRANSFER"]
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin payments.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  React.useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function saveSettings() {
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      await adminUpdatePaymentSettings({
        is_enabled: isEnabled,
        upi_id: upiId || null,
        upi_display_name: upiName || null,
        bank_account_holder: bankHolder || null,
        bank_name: bankName || null,
        bank_account_number: bankAcc || null,
        bank_ifsc: bankIfsc || null,
        upi_qr_url: null,
        accepted_methods: acceptedMethods,
        instructions: instructions || null,
      });
      setFeedback("Manual payment instructions updated.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save payment settings.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Manual Payment Management">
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
          <CardTitle>Payment Instructions Configuration</CardTitle>
          <CardDescription>
            Configure verified UPI and bank transfer details shown to clients. Never enter fake or
            unverified accounts.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <label className="flex items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={isEnabled}
              onChange={(e) => setIsEnabled(e.target.checked)}
            />
            Enable manual payment submissions
          </label>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="adm-upi">UPI ID</Label>
              <Input id="adm-upi" value={upiId} onChange={(e) => setUpiId(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="adm-upi-name">UPI Display Name</Label>
              <Input
                id="adm-upi-name"
                value={upiName}
                onChange={(e) => setUpiName(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="adm-bank-holder">Bank Account Holder</Label>
              <Input
                id="adm-bank-holder"
                value={bankHolder}
                onChange={(e) => setBankHolder(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="adm-bank-name">Bank Name</Label>
              <Input
                id="adm-bank-name"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="adm-bank-acc">Account Number</Label>
              <Input id="adm-bank-acc" value={bankAcc} onChange={(e) => setBankAcc(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="adm-bank-ifsc">IFSC Code</Label>
              <Input
                id="adm-bank-ifsc"
                value={bankIfsc}
                onChange={(e) => setBankIfsc(e.target.value)}
              />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="adm-pay-inst">Instructions</Label>
            <Input
              id="adm-pay-inst"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Include your order number in the payment remark."
            />
          </div>
          <Button disabled={busy} onClick={() => void saveSettings()}>
            Save Payment Settings
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Verification Queue</CardTitle>
          <CardDescription>
            Independently verify receipt of funds before approving any submission.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by transaction reference..."
                className="pl-9"
              />
            </div>
            <select
              aria-label="Filter by payment status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
            >
              <option value="">All Statuses</option>
              <option value="SUBMITTED">Submitted</option>
              <option value="UNDER_REVIEW">Under Review</option>
              <option value="SUCCEEDED">Approved</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>

          {loading ? (
            <Skeleton className="h-28 w-full" />
          ) : items.length === 0 ? (
            <EmptyState
              icon={Landmark}
              title="No payment submissions"
              description="Submitted client payments will appear here for manual verification."
            />
          ) : (
            <div className="space-y-3">
              {items.map((p) => (
                <div key={p.id} className="space-y-2 rounded-lg border border-border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="space-y-0.5">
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
                        {p.payment_method} · Ref: {p.transaction_reference || "Cash"} ·{" "}
                        {p.currency} {p.amount}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {p.has_proof ? (
                        <Button asChild size="sm" variant="outline">
                          <a
                            href={getPaymentProofDownloadUrl(p.id)}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            <Download className="mr-1 h-3.5 w-3.5" /> Proof
                          </a>
                        </Button>
                      ) : null}
                      <Button asChild size="sm" variant="ghost">
                        <Link href={`/admin/orders/${p.order_id}`}>Order</Link>
                      </Button>
                    </div>
                  </div>

                  {p.status === "SUBMITTED" || p.status === "UNDER_REVIEW" ? (
                    <div className="flex flex-col gap-2 border-t border-border pt-2 sm:flex-row">
                      {p.status === "SUBMITTED" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() => {
                            void (async () => {
                              setBusy(true);
                              try {
                                await adminMarkPaymentUnderReview(p.id);
                                setFeedback("Marked under review.");
                                await loadAll();
                              } catch (err) {
                                setError(err instanceof Error ? err.message : "Action failed.");
                              } finally {
                                setBusy(false);
                              }
                            })();
                          }}
                        >
                          Mark Under Review
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        disabled={busy}
                        onClick={() => {
                          void (async () => {
                            setBusy(true);
                            try {
                              await adminApprovePayment(p.id);
                              setFeedback("Payment approved and order updated atomically.");
                              await loadAll();
                            } catch (err) {
                              setError(err instanceof Error ? err.message : "Approval failed.");
                            } finally {
                              setBusy(false);
                            }
                          })();
                        }}
                      >
                        Approve Payment
                      </Button>
                      <Input
                        value={rejectReasons[p.id] ?? ""}
                        onChange={(e) =>
                          setRejectReasons((prev) => ({ ...prev, [p.id]: e.target.value }))
                        }
                        placeholder="Mandatory rejection reason..."
                        className="flex-1"
                      />
                      <Button
                        size="sm"
                        variant="destructive"
                        disabled={busy || (rejectReasons[p.id]?.trim().length ?? 0) < 5}
                        onClick={() => {
                          void (async () => {
                            setBusy(true);
                            try {
                              await adminRejectPayment(p.id, rejectReasons[p.id]!.trim());
                              setFeedback("Payment rejected with recorded reason.");
                              await loadAll();
                            } catch (err) {
                              setError(err instanceof Error ? err.message : "Rejection failed.");
                            } finally {
                              setBusy(false);
                            }
                          })();
                        }}
                      >
                        Reject
                      </Button>
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </ProfileShell>
  );
}
