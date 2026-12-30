"use client";

import * as React from "react";
import { FileText, Loader2 } from "lucide-react";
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
  type QuotationRequest,
} from "@/lib/api/pricing";

export default function VendorQuotationsPage() {
  const [requests, setRequests] = React.useState<QuotationRequest[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const [quoteForm, setQuoteForm] = React.useState({
    pricing_model: "CUSTOM_QUOTE" as PricingModel,
    base_price: "500",
    rate_per_unit: "0",
    additional_charge: "0",
    discount_amount: "0",
    valid_hours: "72",
    breakdown_notes: "",
  });

  const load = React.useCallback(async () => {
    try {
      setRequests(await pricingApi.listVendorQuotations());
    } catch {
      toast.error("Unable to load incoming quotation requests.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleSubmitQuote = async (requestId: string) => {
    setSubmitting(true);
    try {
      await pricingApi.submitQuote(requestId, {
        pricing_model: quoteForm.pricing_model,
        base_price: quoteForm.base_price || "0",
        rate_per_unit: quoteForm.rate_per_unit || "0",
        additional_charge: quoteForm.additional_charge || "0",
        discount_amount: quoteForm.discount_amount || "0",
        valid_hours: Number(quoteForm.valid_hours) || 72,
        breakdown_notes: quoteForm.breakdown_notes.trim() || null,
      });
      toast.success("Quotation submitted with immutable price snapshot");
      setActiveId(null);
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Failed to submit quote.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async (requestId: string) => {
    const reason = prompt("Optional reason for declining this request:") || "";
    try {
      await pricingApi.vendorRejectRequest(requestId, reason);
      toast.success("Request rejected");
      await load();
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Reject failed.");
    }
  };

  return (
    <ProfileShell portal="vendor" pageTitle="Incoming Quotation Requests">
      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : requests.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No quotation requests yet"
          description="Incoming requests from clients will appear here for quoting and breakdown review."
        />
      ) : (
        <div className="space-y-4">
          {requests.map((req) => {
            const canQuote = !["ACCEPTED", "CANCELLED"].includes(req.status);
            const latestQuote = req.quotations[0];
            return (
              <Card key={req.id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{req.title}</CardTitle>
                      <CardDescription>
                        {req.service_name} · {req.work_mode} · {req.complexity_level}
                        {req.page_count ? ` · ${req.page_count} pages` : ""}
                        {req.word_count ? ` · ${req.word_count} words` : ""}
                      </CardDescription>
                    </div>
                    <Badge variant={req.status === "ACCEPTED" ? "success" : "secondary"}>
                      {req.status}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 text-sm">
                  {req.additional_instructions ? (
                    <p className="text-xs text-muted-foreground">{req.additional_instructions}</p>
                  ) : null}

                  {latestQuote ? (
                    <div className="rounded-md border border-border bg-muted/30 p-3 font-mono text-xs">
                      <p className="font-semibold text-foreground">
                        Latest Quote v{latestQuote.version_number} ({latestQuote.status})
                      </p>
                      <p className="mt-1 text-muted-foreground">
                        Client total: {formatMoney(latestQuote.client_total_payable, latestQuote.currency)} ·
                        Platform fee: {formatMoney(latestQuote.platform_commission_amount, latestQuote.currency)} ·
                        Your expected earnings:{" "}
                        {formatMoney(latestQuote.writer_expected_earnings, latestQuote.currency)}
                      </p>
                    </div>
                  ) : null}

                  {canQuote ? (
                    activeId === req.id ? (
                      <div className="space-y-3 rounded-md border border-border p-4">
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                          <div className="space-y-1">
                            <Label>Model</Label>
                            <select
                              className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                              value={quoteForm.pricing_model}
                              onChange={(e) =>
                                setQuoteForm({
                                  ...quoteForm,
                                  pricing_model: e.target.value as PricingModel,
                                })
                              }
                            >
                              {Object.entries(PRICING_MODEL_LABELS).map(([k, label]) => (
                                <option key={k} value={k}>
                                  {label}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div className="space-y-1">
                            <Label>Base Price</Label>
                            <Input
                              type="number"
                              min="0"
                              step="0.01"
                              value={quoteForm.base_price}
                              onChange={(e) =>
                                setQuoteForm({ ...quoteForm, base_price: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1">
                            <Label>Valid (Hours)</Label>
                            <Input
                              type="number"
                              min="1"
                              max="720"
                              value={quoteForm.valid_hours}
                              onChange={(e) =>
                                setQuoteForm({ ...quoteForm, valid_hours: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1">
                            <Label>Rate / Unit</Label>
                            <Input
                              type="number"
                              min="0"
                              step="0.01"
                              value={quoteForm.rate_per_unit}
                              onChange={(e) =>
                                setQuoteForm({ ...quoteForm, rate_per_unit: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1">
                            <Label>Additional Charge</Label>
                            <Input
                              type="number"
                              min="0"
                              step="0.01"
                              value={quoteForm.additional_charge}
                              onChange={(e) =>
                                setQuoteForm({ ...quoteForm, additional_charge: e.target.value })
                              }
                            />
                          </div>
                          <div className="space-y-1">
                            <Label>Discount</Label>
                            <Input
                              type="number"
                              min="0"
                              step="0.01"
                              value={quoteForm.discount_amount}
                              onChange={(e) =>
                                setQuoteForm({ ...quoteForm, discount_amount: e.target.value })
                              }
                            />
                          </div>
                        </div>
                        <Input
                          placeholder="Explain the price breakdown for the client..."
                          value={quoteForm.breakdown_notes}
                          onChange={(e) =>
                            setQuoteForm({ ...quoteForm, breakdown_notes: e.target.value })
                          }
                        />
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="lime"
                            disabled={submitting}
                            onClick={() => void handleSubmitQuote(req.id)}
                          >
                            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                            Send Quotation
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setActiveId(null)}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" variant="lime" onClick={() => setActiveId(req.id)}>
                          {latestQuote ? "Revise Quotation" : "Send Quotation"}
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => void handleReject(req.id)}>
                          Decline Request
                        </Button>
                      </div>
                    )
                  ) : null}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </ProfileShell>
  );
}
