"use client";

import * as React from "react";
import { Download, Landmark, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  getClientPaymentInstructions,
  getPaymentProofDownloadUrl,
  listClientOrderPayments,
  PAYMENT_STATUS_LABELS,
  submitManualPayment,
  type ManualPaymentMethod,
  type ManualPaymentRecord,
  type ManualPaymentStatus,
  type PublicPaymentInstructions,
} from "@/lib/api/manual-payments";

interface ManualPaymentPanelProps {
  orderId: string;
  amount: string;
  currency: string;
  orderStatus: string;
  orderPaymentStatus: string;
  onPaymentUpdated: () => void;
}

export function ManualPaymentPanel({
  orderId,
  amount,
  currency,
  orderStatus,
  orderPaymentStatus,
  onPaymentUpdated,
}: ManualPaymentPanelProps) {
  const [instructions, setInstructions] = React.useState<PublicPaymentInstructions | null>(null);
  const [payments, setPayments] = React.useState<ManualPaymentRecord[]>([]);
  const [method, setMethod] = React.useState<ManualPaymentMethod>("UPI");
  const [txRef, setTxRef] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [proofFile, setProofFile] = React.useState<File | null>(null);
  const proofInputRef = React.useRef<HTMLInputElement | null>(null);

  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [feedback, setFeedback] = React.useState<string | null>(null);

  const loadData = React.useCallback(async () => {
    try {
      const [inst, list] = await Promise.all([
        getClientPaymentInstructions(),
        listClientOrderPayments(orderId),
      ]);
      setInstructions(inst);
      setPayments(list);
      if (inst.accepted_methods.length > 0 && inst.accepted_methods[0]) {
        setMethod((prev) =>
          inst.accepted_methods.includes(prev) ? prev : inst.accepted_methods[0]!
        );
      }
    } catch {
      // Errors surfaced when user interacts
    }
  }, [orderId]);

  React.useEffect(() => {
    void loadData();
  }, [loadData]);

  const isPaid = orderPaymentStatus === "SUCCEEDED";
  const hasPendingSubmission = payments.some(
    (p) => p.status === "SUBMITTED" || p.status === "UNDER_REVIEW"
  );
  const canSubmit =
    !isPaid &&
    !hasPendingSubmission &&
    orderStatus !== "CANCELLED" &&
    orderStatus !== "COMPLETED" &&
    Boolean(instructions?.is_configured);

  const statusLabel =
    PAYMENT_STATUS_LABELS[orderPaymentStatus as ManualPaymentStatus] ?? orderPaymentStatus;

  async function handleSubmit() {
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      await submitManualPayment(orderId, {
        payment_method: method,
        transaction_reference: txRef,
        client_notes: notes,
        proof: proofFile,
      });
      setTxRef("");
      setNotes("");
      setProofFile(null);
      if (proofInputRef.current) proofInputRef.current.value = "";
      setFeedback("Payment submitted for admin verification. It is not marked paid until approved.");
      await loadData();
      onPaymentUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit manual payment.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Landmark className="h-4 w-4" /> Manual Payment Verification
            </CardTitle>
            <CardDescription>
              Pay manually via UPI, bank transfer, or cash and submit reference details for admin
              verification. Uploading proof alone does not mark an order as paid.
            </CardDescription>
          </div>
          <Badge
            variant={
              isPaid
                ? "default"
                : orderPaymentStatus === "REJECTED" || orderPaymentStatus === "FAILED"
                  ? "destructive"
                  : "outline"
            }
          >
            {isPaid ? <ShieldCheck className="mr-1 h-3.5 w-3.5" /> : null}
            {statusLabel}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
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

        <div className="rounded-md border border-border p-3 text-sm">
          <p className="text-xs text-muted-foreground">Agreed Payable Amount (Immutable)</p>
          <p className="text-lg font-semibold text-foreground">
            {currency} {amount}
          </p>
        </div>

        {instructions && !instructions.is_configured ? (
          <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-300">
            Manual payment instructions are not yet configured by the administrator. Submissions
            are temporarily disabled.
          </div>
        ) : instructions?.is_configured ? (
          <div className="space-y-1 rounded-md bg-muted/40 p-3 text-xs text-foreground">
            {instructions.upi_id ? (
              <p>
                <span className="font-semibold">UPI ID:</span> {instructions.upi_id}{" "}
                {instructions.upi_display_name ? `(${instructions.upi_display_name})` : ""}
              </p>
            ) : null}
            {instructions.bank_account_number ? (
              <p>
                <span className="font-semibold">Bank:</span> {instructions.bank_name} ·{" "}
                {instructions.bank_account_holder} · A/C {instructions.bank_account_number} · IFSC{" "}
                {instructions.bank_ifsc}
              </p>
            ) : null}
            {instructions.instructions ? (
              <p className="text-muted-foreground">{instructions.instructions}</p>
            ) : null}
          </div>
        ) : null}

        {canSubmit ? (
          <div className="space-y-3 border-t border-border pt-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="manual-pay-method">Payment Method</Label>
                <select
                  id="manual-pay-method"
                  value={method}
                  onChange={(e) => setMethod(e.target.value as ManualPaymentMethod)}
                  className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground"
                >
                  {(instructions?.accepted_methods ?? ["UPI", "BANK_TRANSFER"]).map((m) => (
                    <option key={m} value={m}>
                      {m.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="manual-pay-ref">
                  Transaction Reference {method === "CASH" ? "(Optional)" : "(Required)"}
                </Label>
                <Input
                  id="manual-pay-ref"
                  value={txRef}
                  onChange={(e) => setTxRef(e.target.value)}
                  placeholder="UTR / UPI Ref No."
                />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="manual-pay-notes">Notes (Optional)</Label>
                <Input
                  id="manual-pay-notes"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Sender name or transfer note"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="manual-pay-proof">Receipt Proof (Optional)</Label>
                <Input
                  ref={proofInputRef}
                  id="manual-pay-proof"
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp"
                  onChange={(e) => setProofFile(e.target.files?.[0] ?? null)}
                />
              </div>
            </div>
            <Button
              disabled={busy || (method !== "CASH" && txRef.trim().length < 6)}
              onClick={() => void handleSubmit()}
            >
              {busy ? "Submitting..." : "Submit Payment for Verification"}
            </Button>
          </div>
        ) : null}

        {payments.length > 0 ? (
          <div className="space-y-2 border-t border-border pt-3">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Submission History
            </h4>
            <ul className="space-y-2 text-xs">
              {payments.map((p) => (
                <li
                  key={p.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border p-2.5"
                >
                  <div className="space-y-0.5">
                    <p className="font-medium text-foreground">
                      {p.payment_method.replaceAll("_", " ")} ·{" "}
                      <span className="font-mono">{p.transaction_reference || "Cash"}</span>
                    </p>
                    <p className="text-muted-foreground">
                      {new Date(p.submitted_at).toLocaleString()}
                    </p>
                    {p.rejection_reason ? (
                      <p className="text-destructive">Rejection reason: {p.rejection_reason}</p>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-2">
                    {p.has_proof ? (
                      <Button asChild size="sm" variant="outline">
                        <a
                          href={getPaymentProofDownloadUrl(p.id)}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          <Download className="mr-1 h-3 w-3" /> Proof
                        </a>
                      </Button>
                    ) : null}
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
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
