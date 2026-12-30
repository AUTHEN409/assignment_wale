"use client";

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  fetchClientOrderRefunds,
  requestClientRefund,
  type ManualRefund,
  type PayoutMethod,
} from "@/lib/api/accounting";
import { apiRequest } from "@/lib/api/client";

export interface RefundPaymentOption {
  id: string;
  order_id: string;
  amount: string;
  currency: string;
  status: string;
  transaction_reference?: string | null;
}

export function computeRemainingRefundable(
  payment: Pick<RefundPaymentOption, "id" | "amount">,
  refunds: readonly Pick<ManualRefund, "payment_id" | "amount" | "status">[],
): number {
  const paid = Math.round(Number(payment.amount) * 100);
  const prior = refunds
    .filter((r) => r.payment_id === payment.id && r.status !== "REJECTED")
    .reduce((sum, r) => sum + Math.round(Number(r.amount) * 100), 0);
  return Math.max(0, (paid - prior) / 100);
}

function getErrMsg(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

export function ClientOrderRefundSection({ orderId }: { orderId: string }) {
  const [refunds, setRefunds] = React.useState<ManualRefund[] | null>(null);
  const [verifiedPayments, setVerifiedPayments] = React.useState<RefundPaymentOption[] | null>(
    null,
  );
  const [selectedPaymentId, setSelectedPaymentId] = React.useState<string>("");
  const [loading, setLoading] = React.useState(true);
  const [refundsError, setRefundsError] = React.useState<string | null>(null);
  const [paymentsError, setPaymentsError] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);
  const submitGuardRef = React.useRef(false);

  const [amount, setAmount] = React.useState("");
  const [reason, setReason] = React.useState("");
  const [destType, setDestType] = React.useState<"ORIGINAL_SOURCE" | "UPI" | "BANK_TRANSFER">(
    "ORIGINAL_SOURCE",
  );
  const [upiId, setUpiId] = React.useState("");
  const [holder, setHolder] = React.useState("");
  const [bankName, setBankName] = React.useState("");
  const [acctNo, setAcctNo] = React.useState("");
  const [ifsc, setIfsc] = React.useState("");
  const [confirmed, setConfirmed] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setRefundsError(null);
    setPaymentsError(null);

    const [rRes, pRes] = await Promise.allSettled([
      fetchClientOrderRefunds(orderId),
      apiRequest<{ items?: RefundPaymentOption[] } | RefundPaymentOption[]>("/client/payments"),
    ]);

    if (rRes.status === "fulfilled") {
      setRefunds(rRes.value);
    } else {
      setRefunds(null);
      setRefundsError(getErrMsg(rRes.reason, "Failed to load refund history."));
    }

    if (pRes.status === "fulfilled") {
      const allPayments = Array.isArray(pRes.value) ? pRes.value : (pRes.value.items ?? []);
      const succeeded = allPayments.filter(
        (p) => p.order_id === orderId && p.status === "SUCCEEDED",
      );
      setVerifiedPayments(succeeded);
      setSelectedPaymentId((prev) => {
        if (prev && succeeded.some((p) => p.id === prev)) return prev;
        // Auto-select ONLY when exactly one verified payment exists.
        if (succeeded.length === 1) {
          return succeeded[0]?.id ?? "";
        }
        return "";
      });
    } else {
      setVerifiedPayments(null);
      setPaymentsError(getErrMsg(pRes.reason, "Failed to load verified payments."));
    }

    setLoading(false);
  }, [orderId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const selectedPayment =
    verifiedPayments?.find((p) => p.id === selectedPaymentId) ?? null;

  const remainingRefundable =
    selectedPayment && refunds !== null
      ? computeRemainingRefundable(selectedPayment, refunds)
      : null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (submitGuardRef.current || submitting) return;

    if (!selectedPayment) {
      setError("Please select a verified payment for this refund request.");
      return;
    }
    if (refunds === null) {
      setError("Refund history could not be loaded. Please retry before submitting.");
      return;
    }
    const parsedAmount = Number(amount);
    if (!Number.isFinite(parsedAmount) || parsedAmount <= 0) {
      setError("Enter a valid refund amount greater than 0.");
      return;
    }
    if (remainingRefundable !== null && remainingRefundable <= 0) {
      setError("This payment has no remaining refundable balance.");
      return;
    }
    if (remainingRefundable !== null && parsedAmount > remainingRefundable) {
      setError(
        `Refund amount cannot exceed the remaining refundable balance of ${selectedPayment.currency} ${remainingRefundable.toFixed(2)}.`,
      );
      return;
    }
    if (reason.trim().length < 5) {
      setError("Please enter a refund reason (at least 5 characters).");
      return;
    }
    if (destType === "UPI" && !upiId.trim()) {
      setError("Please enter your UPI ID.");
      return;
    }
    if (
      destType === "BANK_TRANSFER" &&
      (!holder.trim() || !bankName.trim() || !acctNo.trim() || !ifsc.trim())
    ) {
      setError("Please complete all bank account fields for a bank transfer refund.");
      return;
    }
    if (!confirmed) {
      setError("Please confirm that the refund destination belongs to you.");
      return;
    }

    submitGuardRef.current = true;
    setSubmitting(true);
    setError(null);
    setNotice(null);
    const method: PayoutMethod = destType === "BANK_TRANSFER" ? "BANK_TRANSFER" : "UPI";
    try {
      await requestClientRefund(orderId, {
        order_id: orderId,
        payment_id: selectedPayment.id,
        amount: parsedAmount.toFixed(2),
        payment_method: method,
        reason: reason.trim(),
        destination_type: destType,
        destination_upi_id: destType === "UPI" ? upiId.trim() : null,
        destination_account_holder: destType === "BANK_TRANSFER" ? holder.trim() : null,
        destination_bank_name: destType === "BANK_TRANSFER" ? bankName.trim() : null,
        destination_account_number: destType === "BANK_TRANSFER" ? acctNo.trim() : null,
        destination_ifsc_code: destType === "BANK_TRANSFER" ? ifsc.trim().toUpperCase() : null,
        destination_ownership_confirmed: confirmed,
      });
      setNotice(
        "Refund request submitted. Admin destination verification and approval are separate steps before payout.",
      );
      setAmount("");
      setReason("");
      setUpiId("");
      setHolder("");
      setBankName("");
      setAcctNo("");
      setIfsc("");
      setConfirmed(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit refund request.");
    } finally {
      submitGuardRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Manual Refunds</CardTitle>
        <CardDescription>
          Request a full or partial manual refund for a verified payment. Admin destination
          verification, approval, and manual transfer happen in separate audited steps.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
          >
            {error}
          </div>
        ) : null}
        {notice ? (
          <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
            {notice}
          </div>
        ) : null}

        {loading ? (
          <p className="text-xs text-muted-foreground">Loading refund details...</p>
        ) : (
          <>
            {paymentsError ? (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200"
              >
                <span>Could not load verified payments: {paymentsError}</span>
                <Button type="button" size="sm" variant="outline" onClick={() => void load()}>
                  Retry
                </Button>
              </div>
            ) : verifiedPayments && verifiedPayments.length > 0 ? (
              <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border p-3" noValidate>
                {verifiedPayments.length > 1 ? (
                  <div className="space-y-1">
                    <Label htmlFor="refund-payment-select">Select Verified Payment</Label>
                    <select
                      id="refund-payment-select"
                      value={selectedPaymentId}
                      onChange={(e) => {
                        setSelectedPaymentId(e.target.value);
                        setError(null);
                      }}
                      className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                    >
                      <option value="">Choose a verified payment...</option>
                      {verifiedPayments.map((p) => {
                        const rem =
                          refunds !== null ? computeRemainingRefundable(p, refunds) : null;
                        return (
                          <option key={p.id} value={p.id}>
                            {p.currency} {Number(p.amount).toFixed(2)}
                            {p.transaction_reference ? ` (Ref: ${p.transaction_reference})` : ""}
                            {rem !== null ? ` — Remaining: ${p.currency} ${rem.toFixed(2)}` : ""}
                          </option>
                        );
                      })}
                    </select>
                  </div>
                ) : null}

                {selectedPayment ? (
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                    <span>
                      Verified payment:{" "}
                      <strong>
                        {selectedPayment.currency} {Number(selectedPayment.amount).toFixed(2)}
                      </strong>
                    </span>
                    {remainingRefundable !== null ? (
                      <span>
                        Remaining refundable:{" "}
                        <strong>
                          {selectedPayment.currency} {remainingRefundable.toFixed(2)}
                        </strong>
                      </span>
                    ) : (
                      <span className="text-amber-700 dark:text-amber-300">
                        Remaining balance unavailable until refund history loads.
                      </span>
                    )}
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Multiple verified payments exist for this order. Select the payment to refund.
                  </p>
                )}

                {selectedPayment && remainingRefundable !== null && remainingRefundable <= 0 ? (
                  <p className="rounded-md border border-muted bg-muted/40 p-2.5 text-xs text-muted-foreground">
                    This payment has been fully requested or refunded (remaining balance:{" "}
                    {selectedPayment.currency} 0.00).
                  </p>
                ) : (
                  <>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1">
                        <Label htmlFor="refund-amount">
                          Refund Amount ({selectedPayment?.currency ?? "INR"})
                        </Label>
                        <Input
                          id="refund-amount"
                          type="number"
                          step="0.01"
                          min="0.01"
                          max={
                            remainingRefundable !== null
                              ? remainingRefundable.toFixed(2)
                              : undefined
                          }
                          value={amount}
                          onChange={(e) => setAmount(e.target.value)}
                          disabled={!selectedPayment || refunds === null || submitting}
                          required
                        />
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor="refund-dest-type">Refund Destination</Label>
                        <select
                          id="refund-dest-type"
                          value={destType}
                          onChange={(e) =>
                            setDestType(
                              e.target.value as "ORIGINAL_SOURCE" | "UPI" | "BANK_TRANSFER",
                            )
                          }
                          disabled={submitting}
                          className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                        >
                          <option value="ORIGINAL_SOURCE">Original Payment Source</option>
                          <option value="UPI">UPI ID</option>
                          <option value="BANK_TRANSFER">Bank Account</option>
                        </select>
                      </div>
                    </div>

                    {destType === "UPI" ? (
                      <div className="space-y-1">
                        <Label htmlFor="refund-upi">Your UPI ID</Label>
                        <Input
                          id="refund-upi"
                          value={upiId}
                          onChange={(e) => setUpiId(e.target.value)}
                          placeholder="name@upi"
                          disabled={submitting}
                          required
                        />
                      </div>
                    ) : null}

                    {destType === "BANK_TRANSFER" ? (
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div className="space-y-1">
                          <Label htmlFor="refund-holder">Account Holder Name</Label>
                          <Input
                            id="refund-holder"
                            value={holder}
                            onChange={(e) => setHolder(e.target.value)}
                            disabled={submitting}
                            required
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="refund-bank">Bank Name</Label>
                          <Input
                            id="refund-bank"
                            value={bankName}
                            onChange={(e) => setBankName(e.target.value)}
                            disabled={submitting}
                            required
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="refund-acct">Account Number</Label>
                          <Input
                            id="refund-acct"
                            value={acctNo}
                            onChange={(e) => setAcctNo(e.target.value)}
                            disabled={submitting}
                            required
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="refund-ifsc">IFSC Code</Label>
                          <Input
                            id="refund-ifsc"
                            value={ifsc}
                            onChange={(e) => setIfsc(e.target.value)}
                            disabled={submitting}
                            required
                          />
                        </div>
                      </div>
                    ) : null}

                    <div className="space-y-1">
                      <Label htmlFor="refund-reason">Reason for Refund</Label>
                      <Input
                        id="refund-reason"
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        minLength={5}
                        disabled={submitting}
                        required
                      />
                    </div>

                    <label className="flex items-start gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={confirmed}
                        onChange={(e) => setConfirmed(e.target.checked)}
                        disabled={submitting}
                        className="mt-0.5"
                        required
                      />
                      <span>
                        I confirm that this refund destination belongs to me. Sensitive details are
                        masked after submission and verified by an administrator before payout.
                      </span>
                    </label>

                    <Button
                      type="submit"
                      size="sm"
                      disabled={submitting || !selectedPayment || refunds === null}
                    >
                      {submitting ? "Submitting..." : "Submit Refund Request"}
                    </Button>
                  </>
                )}
              </form>
            ) : (
              <p className="text-xs text-muted-foreground">
                Refunds can only be requested after a manual payment is verified (SUCCEEDED).
              </p>
            )}

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Refund History
              </p>
              {refundsError ? (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-200"
                >
                  <span>Could not load refund history: {refundsError}</span>
                  <Button type="button" size="sm" variant="outline" onClick={() => void load()}>
                    Retry
                  </Button>
                </div>
              ) : !refunds || refunds.length === 0 ? (
                <p className="text-xs text-muted-foreground">No refund requests on this order.</p>
              ) : (
                refunds.map((r) => (
                  <div key={r.id} className="space-y-1 rounded-md border p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">
                        {r.currency} {Number(r.amount).toFixed(2)}
                      </span>
                      <div className="flex items-center gap-2">
                        <Badge variant={r.destination_verified ? "default" : "outline"}>
                          {r.destination_verified ? "Destination Verified" : "Pending Verification"}
                        </Badge>
                        <Badge variant="outline">{r.status}</Badge>
                      </div>
                    </div>
                    <p className="text-muted-foreground">{r.reason}</p>
                    <p className="text-muted-foreground">
                      Destination: {r.destination_type ?? "—"}{" "}
                      {r.destination_upi_masked ? `(${r.destination_upi_masked})` : ""}{" "}
                      {r.destination_account_number_masked
                        ? `(${r.destination_account_number_masked} / ${r.destination_ifsc_masked ?? "—"})`
                        : ""}
                    </p>
                    {r.transaction_reference ? (
                      <p className="font-mono">UTR: {r.transaction_reference}</p>
                    ) : null}
                    {r.review_reason ? (
                      <p className="text-muted-foreground">Admin note: {r.review_reason}</p>
                    ) : null}
                  </div>
                ))
              )}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
