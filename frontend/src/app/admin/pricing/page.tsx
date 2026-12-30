"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  formatMoney,
  pricingApi,
  type AdminQuotationStats,
  type PlatformPolicy,
  type PricingAuditLog,
} from "@/lib/api/pricing";

export default function AdminPricingPage() {
  const [policy, setPolicy] = React.useState<PlatformPolicy | null>(null);
  const [stats, setStats] = React.useState<AdminQuotationStats | null>(null);
  const [logs, setLogs] = React.useState<PricingAuditLog[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [reason, setReason] = React.useState("");

  const load = React.useCallback(async () => {
    try {
      const [p, q, a] = await Promise.all([
        pricingApi.getPolicy("WRITER_QUOTATION"),
        pricingApi.adminListQuotations(),
        pricingApi.adminAuditLogs(),
      ]);
      setPolicy(p);
      setStats(q.stats);
      setLogs(a);
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to load admin pricing.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!policy) return;
    setSaving(true);
    try {
      const updated = await pricingApi.updatePolicy("WRITER_QUOTATION", {
        currency: policy.currency,
        min_price: policy.min_price,
        max_price: policy.max_price,
        commission_rate_pct: policy.commission_rate_pct,
        max_urgency_surcharge_pct: policy.max_urgency_surcharge_pct,
        max_complexity_surcharge_pct: policy.max_complexity_surcharge_pct,
        max_discount_pct: policy.max_discount_pct,
        enabled_pricing_models: policy.enabled_pricing_models,
        default_quote_validity_hours: policy.default_quote_validity_hours,
        is_active: policy.is_active,
        reason: reason.trim() || null,
      });
      setPolicy(updated);
      setReason("");
      toast.success("Platform pricing policy updated & audited");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Policy update failed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <ProfileShell portal="admin" pageTitle="Admin Pricing Control Center">
      {loading ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <>
          {stats ? (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">Total Requests</p>
                  <p className="font-mono text-2xl font-bold">{stats.total_requests}</p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">Accepted Quotes</p>
                  <p className="font-mono text-2xl font-bold">{stats.accepted_count}</p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">Accepted Value</p>
                  <p className="font-mono text-lg font-bold">
                    {formatMoney(stats.total_accepted_value, stats.currency)}
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">Expected Commission</p>
                  <p className="font-mono text-lg font-bold text-primary">
                    {formatMoney(stats.total_expected_commission, stats.currency)}
                  </p>
                </CardContent>
              </Card>
            </div>
          ) : null}

          {policy ? (
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-base">Platform Pricing Policy</CardTitle>
                    <CardDescription>
                      Scope: <span className="font-mono">{policy.policy_scope}</span> (separate from
                      future Notes Marketplace policy scope)
                    </CardDescription>
                  </div>
                  <Badge variant="lime">{policy.currency}</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <form
                  onSubmit={(e) => void handleSave(e)}
                  className="grid grid-cols-1 gap-4 sm:grid-cols-3"
                >
                  <div className="space-y-1">
                    <Label>Min Price</Label>
                    <Input
                      type="number"
                      min="0"
                      step="0.01"
                      value={policy.min_price}
                      onChange={(e) => setPolicy({ ...policy, min_price: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Max Price</Label>
                    <Input
                      type="number"
                      min="0"
                      step="0.01"
                      value={policy.max_price}
                      onChange={(e) => setPolicy({ ...policy, max_price: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Commission Rate (%)</Label>
                    <Input
                      type="number"
                      min="0"
                      max="50"
                      step="0.1"
                      value={policy.commission_rate_pct}
                      onChange={(e) =>
                        setPolicy({ ...policy, commission_rate_pct: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Max Urgency Surcharge (%)</Label>
                    <Input
                      type="number"
                      min="0"
                      step="0.5"
                      value={policy.max_urgency_surcharge_pct}
                      onChange={(e) =>
                        setPolicy({ ...policy, max_urgency_surcharge_pct: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Max Complexity Surcharge (%)</Label>
                    <Input
                      type="number"
                      min="0"
                      step="0.5"
                      value={policy.max_complexity_surcharge_pct}
                      onChange={(e) =>
                        setPolicy({ ...policy, max_complexity_surcharge_pct: e.target.value })
                      }
                    />
                  </div>
                  <div className="space-y-1">
                    <Label>Max Discount (%)</Label>
                    <Input
                      type="number"
                      min="0"
                      max="80"
                      step="0.5"
                      value={policy.max_discount_pct}
                      onChange={(e) => setPolicy({ ...policy, max_discount_pct: e.target.value })}
                    />
                  </div>
                  <div className="space-y-1 sm:col-span-3">
                    <Label>Audit Reason</Label>
                    <Input
                      placeholder="Why are you changing this pricing policy?"
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <Button type="submit" variant="lime" disabled={saving}>
                      {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                      Save Policy
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Pricing Audit Log</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {logs.length ? (
                logs.map((entry) => (
                  <div key={entry.id} className="rounded-md border border-border p-3">
                    <div className="flex flex-wrap justify-between gap-2">
                      <span className="font-semibold">
                        {entry.action} ({entry.entity_type})
                      </span>
                      <span className="font-mono text-muted-foreground">
                        {new Date(entry.created_at).toISOString().replace("T", " ").slice(0, 19)} UTC
                      </span>
                    </div>
                    {entry.reason ? <p className="mt-1 text-muted-foreground">{entry.reason}</p> : null}
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No pricing policy changes logged yet.</p>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </ProfileShell>
  );
}
