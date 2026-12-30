"use client";

import * as React from "react";
import { Loader2, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  formatMoney,
  pricingApi,
  PRICING_MODEL_LABELS,
  type PricingModel,
  type ServiceCategory,
  type VendorServicePricing,
  type WorkMode,
} from "@/lib/api/pricing";

export default function VendorPricingPage() {
  const [services, setServices] = React.useState<ServiceCategory[]>([]);
  const [items, setItems] = React.useState<VendorServicePricing[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);

  const [form, setForm] = React.useState({
    service_category_id: "",
    work_mode: "BOTH" as WorkMode,
    pricing_model: "PER_PAGE" as PricingModel,
    base_price: "0",
    rate_per_unit: "50",
    minimum_order_amount: "100",
    complexity_advanced: "25",
    urgency_under_24h: "30",
    custom_pricing_notes: "",
  });

  const load = React.useCallback(async () => {
    try {
      const [svcs, pricings] = await Promise.all([
        pricingApi.listServices(),
        pricingApi.myPricing(),
      ]);
      setServices(svcs);
      setItems(pricings);
      if (svcs.length && !form.service_category_id) {
        setForm((prev) => ({
          ...prev,
          service_category_id: svcs[0]!.id,
          pricing_model: svcs[0]!.default_pricing_model,
        }));
      }
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        toast.error("Create your vendor profile first before configuring pricing.");
      } else {
        toast.error("Failed to load pricing settings.");
      }
    } finally {
      setLoading(false);
    }
  }, [form.service_category_id]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await pricingApi.createPricing({
        service_category_id: form.service_category_id,
        work_mode: form.work_mode,
        pricing_model: form.pricing_model,
        base_price: form.base_price || "0",
        rate_per_unit: form.rate_per_unit || "0",
        minimum_order_amount: form.minimum_order_amount || "0",
        complexity_surcharges: {
          ADVANCED: form.complexity_advanced || "0",
        },
        urgency_surcharges: {
          UNDER_24H: form.urgency_under_24h || "0",
        },
        custom_pricing_notes: form.custom_pricing_notes.trim() || null,
        is_active: true,
      });
      toast.success("Service pricing added");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to save pricing.");
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (item: VendorServicePricing) => {
    try {
      await pricingApi.updatePricing(item.id, { is_active: !item.is_active });
      toast.success(item.is_active ? "Service disabled" : "Service enabled");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to update status.");
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Remove this pricing configuration? Historical quotations remain unchanged.")) {
      return;
    }
    try {
      await pricingApi.deletePricing(id);
      toast.success("Pricing removed");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Delete failed.");
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Pricing Dashboard">
      {loading ? (
        <Skeleton className="h-80 w-full" />
      ) : (
        <>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Add Service Pricing</CardTitle>
              <CardDescription>
                Updating pricing never alters previously issued or accepted quotations. All rates are
                validated against platform limits on the server.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => void handleCreate(e)}
                className="grid grid-cols-1 gap-4 sm:grid-cols-3"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="pr-service">Service Category</Label>
                  <select
                    id="pr-service"
                    className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                    value={form.service_category_id}
                    onChange={(e) => setForm({ ...form, service_category_id: e.target.value })}
                  >
                    {services.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-mode">Work Mode</Label>
                  <select
                    id="pr-mode"
                    className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                    value={form.work_mode}
                    onChange={(e) => setForm({ ...form, work_mode: e.target.value as WorkMode })}
                  >
                    <option value="BOTH">Digital &amp; Handwritten</option>
                    <option value="DIGITAL">Digital only</option>
                    <option value="HANDWRITTEN">Handwritten only</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-model">Pricing Model</Label>
                  <select
                    id="pr-model"
                    className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                    value={form.pricing_model}
                    onChange={(e) =>
                      setForm({ ...form, pricing_model: e.target.value as PricingModel })
                    }
                  >
                    {Object.entries(PRICING_MODEL_LABELS).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-base">Base Price</Label>
                  <Input
                    id="pr-base"
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.base_price}
                    onChange={(e) => setForm({ ...form, base_price: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-rate">Rate per Unit</Label>
                  <Input
                    id="pr-rate"
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.rate_per_unit}
                    onChange={(e) => setForm({ ...form, rate_per_unit: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-min">Minimum Order Amount</Label>
                  <Input
                    id="pr-min"
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.minimum_order_amount}
                    onChange={(e) => setForm({ ...form, minimum_order_amount: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-comp">Advanced Complexity (%)</Label>
                  <Input
                    id="pr-comp"
                    type="number"
                    min="0"
                    step="0.5"
                    value={form.complexity_advanced}
                    onChange={(e) => setForm({ ...form, complexity_advanced: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="pr-urg">Under 24h Urgency (%)</Label>
                  <Input
                    id="pr-urg"
                    type="number"
                    min="0"
                    step="0.5"
                    value={form.urgency_under_24h}
                    onChange={(e) => setForm({ ...form, urgency_under_24h: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5 sm:col-span-3">
                  <Label htmlFor="pr-notes">Notes (optional)</Label>
                  <Input
                    id="pr-notes"
                    placeholder="Scope notes or custom quotation criteria"
                    value={form.custom_pricing_notes}
                    onChange={(e) => setForm({ ...form, custom_pricing_notes: e.target.value })}
                  />
                </div>

                <div className="sm:col-span-3">
                  <Button type="submit" variant="lime" disabled={saving || !form.service_category_id}>
                    {saving ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Plus className="h-4 w-4" />
                    )}
                    Save Pricing Rule
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {items.length === 0 ? (
            <EmptyState
              icon={Plus}
              title="No pricing configurations yet"
              description="Add rates for your academic services so clients can request accurate estimates."
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {items.map((item) => (
                <Card key={item.id}>
                  <CardContent className="space-y-3 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold">{item.service_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {PRICING_MODEL_LABELS[item.pricing_model]} · {item.work_mode}
                        </p>
                      </div>
                      <Badge variant={item.is_active ? "success" : "secondary"}>
                        {item.is_active ? "Active" : "Disabled"}
                      </Badge>
                    </div>
                    <div className="grid grid-cols-3 gap-2 font-mono text-xs">
                      <div className="rounded border border-border p-2">
                        <p className="text-[10px] text-muted-foreground">Base</p>
                        <p className="font-semibold">{formatMoney(item.base_price, item.currency)}</p>
                      </div>
                      <div className="rounded border border-border p-2">
                        <p className="text-[10px] text-muted-foreground">Per Unit</p>
                        <p className="font-semibold">{formatMoney(item.rate_per_unit, item.currency)}</p>
                      </div>
                      <div className="rounded border border-border p-2">
                        <p className="text-[10px] text-muted-foreground">Min Order</p>
                        <p className="font-semibold">
                          {formatMoney(item.minimum_order_amount, item.currency)}
                        </p>
                      </div>
                    </div>
                    <div className="flex justify-end gap-2">
                      <Button variant="outline" size="sm" onClick={() => void toggleActive(item)}>
                        {item.is_active ? "Disable" : "Enable"}
                      </Button>
                      <Button variant="outline" size="icon" onClick={() => void handleDelete(item.id)}>
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </ProfileShell>
  );
}
