"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  approveAdminRefund,
  fetchAdminFinanceSummary,
  fetchAdminFinancialAuditEvents,
  fetchAdminLedger,
  fetchAdminPayouts,
  fetchAdminRefunds,
  fetchAdminWriterBalances,
  markAdminRefundPaid,
  recordAdminPayout,
  rejectAdminRefund,
  verifyAdminRefundDestination,
  type AdminFinanceSummary,
  type AdminWriterBalanceItem,
  type FinancialAuditEvent,
  type JournalEntry,
  type ManualRefund,
  type PayoutMethod,
  type VendorPayout,
} from "@/lib/api/accounting";

function fmtInr(val: string, currency = "INR") {
  return `${currency} ${Number(val).toFixed(2)}`;
}

export default function AdminFinancePage() {
  const [summary, setSummary] = React.useState<AdminFinanceSummary | null>(null);
  const [payouts, setPayouts] = React.useState<VendorPayout[]>([]);
  const [refunds, setRefunds] = React.useState<ManualRefund[]>([]);
  const [ledger, setLedger] = React.useState<JournalEntry[]>([]);
  const [auditEvents, setAuditEvents] = React.useState<FinancialAuditEvent[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const [vendorProfileId, setVendorProfileId] = React.useState("");
  const [writerSearch, setWriterSearch] = React.useState("");
  const [writerBalances, setWriterBalances] = React.useState<AdminWriterBalanceItem[]>([]);
  const [writerBalancesError, setWriterBalancesError] = React.useState<string | null>(null);
  const [payoutAmount, setPayoutAmount] = React.useState("");
  const [payoutMethod, setPayoutMethod] = React.useState<PayoutMethod>("UPI");
  const [payoutRef, setPayoutRef] = React.useState("");
  const [payoutNotes, setPayoutNotes] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);

  const [refundUtrs, setRefundUtrs] = React.useState<Record<string, string>>({});

  const loadAll = React.useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      setWriterBalancesError(null);
      const [s, p, r, l, a, wbRes] = await Promise.all([
        fetchAdminFinanceSummary(),
        fetchAdminPayouts(),
        fetchAdminRefunds(),
        fetchAdminLedger(50, 0),
        fetchAdminFinancialAuditEvents(50),
        fetchAdminWriterBalances()
          .then((items) => ({ ok: true as const, items }))
          .catch((err: unknown) => ({
            ok: false as const,
            error: err instanceof Error ? err.message : "Failed to load writer balances.",
          })),
      ]);
      setSummary(s);
      setPayouts(p);
      setRefunds(r);
      setLedger(l);
      setAuditEvents(a);
      if (wbRes.ok) {
        setWriterBalances(wbRes.items);
      } else {
        setWriterBalances([]);
        setWriterBalancesError(wbRes.error);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load finance dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleRecordPayout(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      await recordAdminPayout({
        vendor_profile_id: vendorProfileId.trim(),
        amount: payoutAmount.trim(),
        payment_method: payoutMethod,
        transaction_reference: payoutRef.trim(),
        notes: payoutNotes.trim() || null,
      });
      setNotice("Manual writer payout recorded and posted to ledger.");
      setVendorProfileId("");
      setPayoutAmount("");
      setPayoutRef("");
      setPayoutNotes("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record payout.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRefundAction(
    refundId: string,
    action: "verify-destination" | "approve" | "reject" | "mark-paid",
  ) {
    setError(null);
    setNotice(null);
    try {
      if (action === "verify-destination") {
        await verifyAdminRefundDestination(
          refundId,
          "Destination verified by admin against client ownership confirmation.",
        );
        setNotice("Client refund destination verified.");
      } else if (action === "approve") {
        await approveAdminRefund(refundId, "Approved by admin for manual refund transfer.");
        setNotice("Refund approved.");
      } else if (action === "reject") {
        await rejectAdminRefund(refundId, "Rejected by admin after review.");
        setNotice("Refund rejected.");
      } else {
        const ref = (refundUtrs[refundId] ?? "").trim();
        if (ref.length < 6) {
          setError("Enter a valid UTR / transaction reference (at least 6 characters).");
          return;
        }
        await markAdminRefundPaid(refundId, {
          transaction_reference: ref,
          review_reason: "Manual refund transfer verified.",
        });
        setNotice("Refund marked as PAID and reversing journal posted.");
      }
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refund action failed.");
    }
  }

  return (
    <ProfileShell portal="admin" pageTitle="Finance & Accounting">
      {error ? (
        <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      ) : null}

      {loading || !summary ? (
        <p className="text-sm text-muted-foreground">Loading accounting summary...</p>
      ) : (
        <>
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              Double-entry manual accounting ledger (no online gateway / no automated bank transfers).
            </p>
            <Badge variant={summary.ledger_balanced ? "default" : "destructive"}>
              {summary.ledger_balanced ? "Ledger Balanced (DR = CR)" : "Ledger Imbalance"}
            </Badge>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Verified Revenue</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.total_verified_revenue, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Platform Commission</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.platform_commission_revenue, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Writer Payable Balance</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.writer_payable_balance, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Writer Receivables (Recoverable)</CardDescription>
                <CardTitle className="text-2xl text-amber-600 dark:text-amber-400">
                  {fmtInr(summary.writer_receivable_balance, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Client Funds Held</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.client_funds_held, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Writer Payouts</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.total_writer_payouts, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Refunds Paid</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(summary.total_refunds_paid, summary.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending Refund Requests</CardDescription>
                <CardTitle className="text-2xl">{summary.pending_refund_requests}</CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Record Manual Writer Payout</CardTitle>
              <CardDescription>
                Record a payout only after manually transferring funds via UPI or bank transfer.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleRecordPayout} className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="writer-search">Search &amp; Select Writer</Label>
                  {writerBalancesError ? (
                    <div
                      role="alert"
                      className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2.5 text-xs text-amber-800 dark:text-amber-200"
                    >
                      Writer balance selector unavailable ({writerBalancesError}). Other finance
                      sections remain usable. Refresh to retry.
                    </div>
                  ) : null}
                  <Input
                    id="writer-search"
                    value={writerSearch}
                    onChange={(e) => setWriterSearch(e.target.value)}
                    placeholder="Filter writers by name..."
                    disabled={Boolean(writerBalancesError)}
                  />
                  <select
                    id="vendor-id"
                    value={vendorProfileId}
                    onChange={(e) => setVendorProfileId(e.target.value)}
                    required
                    disabled={Boolean(writerBalancesError)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm disabled:opacity-50"
                  >
                    <option value="">
                      {writerBalancesError ? "Writer list unavailable" : "Select a writer..."}
                    </option>
                    {writerBalances
                      .filter((w) =>
                        writerSearch.trim()
                          ? w.display_name.toLowerCase().includes(writerSearch.trim().toLowerCase())
                          : true,
                      )
                      .map((w) => (
                        <option key={w.vendor_profile_id} value={w.vendor_profile_id}>
                          {w.display_name} — Payable: {w.currency}{" "}
                          {Number(w.available_payable_balance).toFixed(2)} | Recoverable:{" "}
                          {w.currency} {Number(w.outstanding_recoverable_balance).toFixed(2)}
                        </option>
                      ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="payout-amount">Amount (INR)</Label>
                  <Input
                    id="payout-amount"
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={payoutAmount}
                    onChange={(e) => setPayoutAmount(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="payout-method">Method</Label>
                  <select
                    id="payout-method"
                    value={payoutMethod}
                    onChange={(e) => setPayoutMethod(e.target.value as PayoutMethod)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="UPI">UPI</option>
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="payout-ref">UTR / Transaction Reference</Label>
                  <Input
                    id="payout-ref"
                    value={payoutRef}
                    onChange={(e) => setPayoutRef(e.target.value)}
                    minLength={6}
                    required
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="payout-notes">Notes (optional)</Label>
                  <Input
                    id="payout-notes"
                    value={payoutNotes}
                    onChange={(e) => setPayoutNotes(e.target.value)}
                  />
                </div>
                <div className="sm:col-span-2">
                  <Button type="submit" disabled={submitting}>
                    {submitting ? "Recording..." : "Record Paid Payout"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Manual Refund Queue</CardTitle>
              <CardDescription>Approve, reject, or record completed manual client refunds.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {refunds.length === 0 ? (
                <p className="text-sm text-muted-foreground">No refund requests found.</p>
              ) : (
                refunds.map((r) => (
                  <div
                    key={r.id}
                    className="flex flex-col gap-3 rounded-lg border p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1 text-sm">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold">{fmtInr(r.amount, r.currency)}</span>
                        <Badge variant="outline">{r.status}</Badge>
                        <span className="text-xs text-muted-foreground">{r.payment_method}</span>
                      </div>
                      <p className="text-muted-foreground">{r.reason}</p>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <span>Destination: {r.destination_type ?? "—"}</span>
                        {r.destination_upi_masked ? (
                          <span className="font-mono">({r.destination_upi_masked})</span>
                        ) : null}
                        {r.destination_account_number_masked ? (
                          <span className="font-mono">
                            ({r.destination_account_number_masked} / {r.destination_ifsc_masked ?? "—"})
                          </span>
                        ) : null}
                        <Badge variant={r.destination_verified ? "default" : "outline"}>
                          {r.destination_verified ? "Destination Verified" : "Unverified Destination"}
                        </Badge>
                      </div>
                      {r.transaction_reference ? (
                        <p className="font-mono text-xs">UTR: {r.transaction_reference}</p>
                      ) : null}
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {r.status === "REQUESTED" ? (
                        <>
                          {!r.destination_verified ? (
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => void handleRefundAction(r.id, "verify-destination")}
                            >
                              Verify Destination
                            </Button>
                          ) : null}
                          <Button
                            size="sm"
                            disabled={!r.destination_verified}
                            onClick={() => void handleRefundAction(r.id, "approve")}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleRefundAction(r.id, "reject")}
                          >
                            Reject
                          </Button>
                        </>
                      ) : null}
                      {r.status === "APPROVED" ? (
                        <>
                          <Input
                            className="h-8 w-44"
                            placeholder="Refund UTR"
                            value={refundUtrs[r.id] ?? ""}
                            onChange={(e) =>
                              setRefundUtrs((prev) => ({ ...prev, [r.id]: e.target.value }))
                            }
                          />
                          <Button size="sm" onClick={() => void handleRefundAction(r.id, "mark-paid")}>
                            Mark Paid
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleRefundAction(r.id, "reject")}
                          >
                            Reject
                          </Button>
                        </>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {summary.writer_receivables.length > 0 || summary.recovery_history.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Writer Receivables &amp; Recovery History</CardTitle>
                <CardDescription>
                  Outstanding post-payout refund balances and automatic future-earnings recoveries.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {summary.writer_receivables.length > 0 ? (
                  <div className="space-y-2 text-sm">
                    {summary.writer_receivables.map((wr) => (
                      <div
                        key={wr.vendor_profile_id}
                        className="flex items-center justify-between rounded-lg border p-3"
                      >
                        <span>{wr.vendor_display_name ?? wr.vendor_profile_id}</span>
                        <span className="font-mono font-semibold text-amber-600 dark:text-amber-400">
                          {fmtInr(wr.recoverable_balance, wr.currency)}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : null}
                {summary.recovery_history.length > 0 ? (
                  <div className="space-y-2 text-xs">
                    {summary.recovery_history.map((item) => (
                      <div
                        key={`${item.journal_entry_id}-${item.entry_type}`}
                        className="flex flex-wrap justify-between gap-2 border-b pb-2 last:border-0"
                      >
                        <span>
                          <strong>{item.entry_type}</strong> — {item.description}
                        </span>
                        <span className="font-mono">{fmtInr(item.amount, item.currency)}</span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Recorded Writer Payouts</CardTitle>
            </CardHeader>
            <CardContent>
              {payouts.length === 0 ? (
                <p className="text-sm text-muted-foreground">No writer payouts recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-2 pr-4">Date</th>
                        <th className="py-2 pr-4">Writer</th>
                        <th className="py-2 pr-4">Amount</th>
                        <th className="py-2 pr-4">Method</th>
                        <th className="py-2 pr-4">UTR</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {payouts.map((p) => (
                        <tr key={p.id} className="border-b last:border-0">
                          <td className="py-2 pr-4">
                            {new Date(p.paid_at ?? p.created_at).toLocaleDateString()}
                          </td>
                          <td className="py-2 pr-4">{p.vendor_display_name ?? p.vendor_profile_id}</td>
                          <td className="py-2 pr-4 font-medium">{fmtInr(p.amount, p.currency)}</td>
                          <td className="py-2 pr-4">{p.payment_method}</td>
                          <td className="py-2 pr-4 font-mono text-xs">{p.transaction_reference ?? "—"}</td>
                          <td className="py-2">
                            <Badge variant="outline">{p.status}</Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Immutable Double-Entry Ledger</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {ledger.length === 0 ? (
                <p className="text-sm text-muted-foreground">No journal entries posted yet.</p>
              ) : (
                ledger.map((e) => (
                  <div key={e.id} className="rounded-lg border p-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{e.entry_type}</span>
                      <span className="text-xs text-muted-foreground">
                        {new Date(e.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1 text-muted-foreground">{e.description}</p>
                    <div className="mt-2 grid gap-1 font-mono text-xs">
                      {e.lines.map((ln) => (
                        <div key={ln.id} className="flex justify-between">
                          <span>
                            {ln.direction === "DEBIT" ? "DR" : "CR"} {ln.account_code ?? ln.account_id}
                          </span>
                          <span>{fmtInr(ln.amount, ln.currency)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Financial Audit Trail</CardTitle>
            </CardHeader>
            <CardContent>
              {auditEvents.length === 0 ? (
                <p className="text-sm text-muted-foreground">No audit events recorded yet.</p>
              ) : (
                <div className="space-y-2 text-xs">
                  {auditEvents.map((ev) => (
                    <div key={ev.id} className="flex flex-wrap justify-between gap-2 border-b pb-2 last:border-0">
                      <span>
                        <strong>{ev.action}</strong> ({ev.actor_role}) — {ev.detail ?? "—"}
                      </span>
                      <span className="text-muted-foreground">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </ProfileShell>
  );
}
