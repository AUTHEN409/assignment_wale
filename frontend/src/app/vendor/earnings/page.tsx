"use client";

import * as React from "react";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  fetchVendorEarnings,
  updateVendorPayoutAccount,
  type PayoutMethod,
  type WriterEarningsSummary,
} from "@/lib/api/accounting";

function fmtInr(val: string, currency = "INR") {
  return `${currency} ${Number(val).toFixed(2)}`;
}

export default function VendorEarningsPage() {
  const [data, setData] = React.useState<WriterEarningsSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [saveMsg, setSaveMsg] = React.useState<string | null>(null);

  const [preferredMethod, setPreferredMethod] = React.useState<PayoutMethod>("UPI");
  const [upiId, setUpiId] = React.useState("");
  const [holder, setHolder] = React.useState("");
  const [bankName, setBankName] = React.useState("");
  const [accountNumber, setAccountNumber] = React.useState("");
  const [ifsc, setIfsc] = React.useState("");

  const load = React.useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchVendorEarnings();
      setData(res);
      if (res.payout_account) {
        setPreferredMethod(res.payout_account.preferred_method);
        setUpiId(res.payout_account.upi_id ?? "");
        setHolder(res.payout_account.account_holder_name ?? "");
        setBankName(res.payout_account.bank_name ?? "");
        setAccountNumber(res.payout_account.account_number ?? "");
        setIfsc(res.payout_account.ifsc_code ?? "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load earnings.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  async function handleSaveAccount(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    setError(null);
    try {
      await updateVendorPayoutAccount({
        preferred_method: preferredMethod,
        upi_id: upiId || null,
        account_holder_name: holder || null,
        bank_name: bankName || null,
        account_number: accountNumber || null,
        ifsc_code: ifsc || null,
      });
      setSaveMsg("Payout account saved.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save payout account.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ProfileShell portal="vendor" pageTitle="Earnings & Payouts">
      {error ? (
        <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      ) : null}
      {saveMsg ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {saveMsg}
        </div>
      ) : null}

      {loading || !data ? (
        <p className="text-sm text-muted-foreground">Loading earnings summary...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Net Total Earned</CardDescription>
                <CardTitle className="text-2xl">{fmtInr(data.total_earnings, data.currency)}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Pending (Active Paid Orders)</CardDescription>
                <CardTitle className="text-2xl">{fmtInr(data.pending_earnings, data.currency)}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Available for Payout</CardDescription>
                <CardTitle className="text-2xl text-emerald-600 dark:text-emerald-400">
                  {fmtInr(data.available_payout_balance, data.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Total Paid Out</CardDescription>
                <CardTitle className="text-2xl">{fmtInr(data.paid_earnings, data.currency)}</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Outstanding Recoverable Balance</CardDescription>
                <CardTitle className="text-2xl text-amber-600 dark:text-amber-400">
                  {fmtInr(data.outstanding_recoverable_balance, data.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Recovered from Future Earnings</CardDescription>
                <CardTitle className="text-2xl">
                  {fmtInr(data.recovered_from_future_earnings, data.currency)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {Number(data.outstanding_recoverable_balance) > 0 ? (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200">
              You have an outstanding recoverable balance of{" "}
              <strong>{fmtInr(data.outstanding_recoverable_balance, data.currency)}</strong> from
              a refund issued after a prior payout. Future completed order earnings will
              automatically offset this balance before new payouts become available.
            </div>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Recovery &amp; Deduction History</CardTitle>
              <CardDescription>
                Immutable ledger records showing post-payout refund receivables and automatic recoveries.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {data.recovery_history.length === 0 ? (
                <p className="text-sm text-muted-foreground">No refund recovery adjustments recorded.</p>
              ) : (
                <div className="space-y-2 text-sm">
                  {data.recovery_history.map((item) => (
                    <div
                      key={`${item.journal_entry_id}-${item.entry_type}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline">{item.entry_type}</Badge>
                          <span className="text-xs text-muted-foreground">
                            {new Date(item.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="mt-1 text-muted-foreground">{item.description}</p>
                      </div>
                      <span className="font-mono font-semibold">
                        {fmtInr(item.amount, item.currency)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Private Payout Account</CardTitle>
              <CardDescription>
                Visible only to you and platform administrators for manual UPI or bank transfer payouts.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSaveAccount} className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="preferred-method">Preferred Method</Label>
                  <select
                    id="preferred-method"
                    value={preferredMethod}
                    onChange={(e) => setPreferredMethod(e.target.value as PayoutMethod)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="UPI">UPI</option>
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                  </select>
                </div>

                {preferredMethod === "UPI" ? (
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="upi-id">UPI ID</Label>
                    <Input
                      id="upi-id"
                      value={upiId}
                      onChange={(e) => setUpiId(e.target.value)}
                      placeholder="yourname@upi"
                      required
                    />
                  </div>
                ) : (
                  <>
                    <div className="space-y-1.5">
                      <Label htmlFor="holder">Account Holder Name</Label>
                      <Input id="holder" value={holder} onChange={(e) => setHolder(e.target.value)} required />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="bank-name">Bank Name</Label>
                      <Input id="bank-name" value={bankName} onChange={(e) => setBankName(e.target.value)} required />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="acct-no">Account Number</Label>
                      <Input
                        id="acct-no"
                        value={accountNumber}
                        onChange={(e) => setAccountNumber(e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="ifsc">IFSC Code</Label>
                      <Input id="ifsc" value={ifsc} onChange={(e) => setIfsc(e.target.value)} required />
                    </div>
                  </>
                )}

                <div className="sm:col-span-2">
                  <Button type="submit" disabled={saving}>
                    {saving ? "Saving..." : "Save Payout Details"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Payout History</CardTitle>
              <CardDescription>
                Completed manual transfers recorded by Assignment Wale administrators.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {data.payouts.length === 0 ? (
                <p className="text-sm text-muted-foreground">No payouts recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-2 pr-4">Date</th>
                        <th className="py-2 pr-4">Amount</th>
                        <th className="py-2 pr-4">Method</th>
                        <th className="py-2 pr-4">UTR / Reference</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.payouts.map((p) => (
                        <tr key={p.id} className="border-b last:border-0">
                          <td className="py-2 pr-4">
                            {new Date(p.paid_at ?? p.created_at).toLocaleDateString()}
                          </td>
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
        </>
      )}
    </ProfileShell>
  );
}
