"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { CheckCircle2, XCircle } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import { formatMoney, pricingApi, type QuotationRequest } from "@/lib/api/pricing";

export default function ClientQuotationDetailPage() {
  const params = useParams<{ request_id: string }>();
  const requestId = params?.request_id || "";

  const [data, setData] = React.useState<QuotationRequest | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [acting, setActing] = React.useState(false);

  const load = React.useCallback(async () => {
    if (!requestId) return;
    try {
      setData(await pricingApi.getClientQuotation(requestId));
    } catch {
      toast.error("Unable to load quotation request.");
    } finally {
      setLoading(false);
    }
  }, [requestId]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleAccept = async (quoteId: string) => {
    if (!confirm("Accept this quotation? Payment processing is handled in a future phase.")) return;
    setActing(true);
    try {
      setData(await pricingApi.acceptQuote(requestId, quoteId));
      toast.success("Quotation accepted");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Accept failed.");
    } finally {
      setActing(false);
    }
  };

  const handleReject = async (quoteId: string) => {
    const reason = prompt("Optional reason for rejecting this quotation:") || "";
    setActing(true);
    try {
      setData(await pricingApi.rejectQuote(requestId, quoteId, reason));
      toast.success("Quotation rejected");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Reject failed.");
    } finally {
      setActing(false);
    }
  };

  return (
    <ProfileShell portal="client" pageTitle="Quotation Details">
      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : data ? (
        <>
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-lg">{data.title}</CardTitle>
                  <CardDescription>
                    Writer: {data.vendor_display_name} · {data.service_name} · {data.work_mode} ·{" "}
                    {data.complexity_level}
                  </CardDescription>
                </div>
                <Badge variant={data.status === "ACCEPTED" ? "success" : "secondary"}>
                  {data.status}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p>
                Deadline: {new Date(data.deadline_at).toISOString().replace("T", " ").slice(0, 16)}{" "}
                UTC
              </p>
              {data.service_address ? (
                <p>
                  Service Location: {data.service_address}, {data.service_city},{" "}
                  {data.service_state} {data.service_pin_code}
                  {data.service_landmark ? ` (Landmark: ${data.service_landmark})` : ""}
                </p>
              ) : null}
              {data.additional_instructions ? <p>{data.additional_instructions}</p> : null}
            </CardContent>
          </Card>

          <div className="space-y-4">
            {data.quotations.length === 0 ? (
              <Card>
                <CardContent className="p-6 text-center text-sm text-muted-foreground">
                  Awaiting a quotation response from the writer.
                </CardContent>
              </Card>
            ) : (
              data.quotations.map((q) => {
                const isPending = q.status === "PENDING";
                return (
                  <Card key={q.id}>
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <CardTitle className="text-base">Quote Version v{q.version_number}</CardTitle>
                        <Badge
                          variant={
                            q.status === "ACCEPTED"
                              ? "success"
                              : q.status === "EXPIRED" || q.status === "REJECTED"
                                ? "destructive"
                                : "warning"
                          }
                        >
                          {q.status}
                        </Badge>
                      </div>
                      <CardDescription>
                        Valid until:{" "}
                        {new Date(q.valid_until).toISOString().replace("T", " ").slice(0, 16)} UTC
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="grid grid-cols-2 gap-2 font-mono text-xs sm:grid-cols-4">
                        <div className="rounded border border-border p-2">
                          <p className="text-[10px] text-muted-foreground">Base</p>
                          <p>{formatMoney(q.base_amount, q.currency)}</p>
                        </div>
                        <div className="rounded border border-border p-2">
                          <p className="text-[10px] text-muted-foreground">Quantity</p>
                          <p>{formatMoney(q.quantity_amount, q.currency)}</p>
                        </div>
                        <div className="rounded border border-border p-2">
                          <p className="text-[10px] text-muted-foreground">Complexity + Urgency</p>
                          <p>
                            {formatMoney(
                              Number(q.complexity_charge) + Number(q.urgency_charge),
                              q.currency
                            )}
                          </p>
                        </div>
                        <div className="rounded border border-primary/40 bg-primary/5 p-2">
                          <p className="text-[10px] text-muted-foreground">Total Payable</p>
                          <p className="font-bold text-primary">
                            {formatMoney(q.client_total_payable, q.currency)}
                          </p>
                        </div>
                      </div>

                      {q.breakdown_notes ? (
                        <p className="text-xs text-muted-foreground">{q.breakdown_notes}</p>
                      ) : null}

                      {isPending ? (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="lime"
                            disabled={acting}
                            onClick={() => void handleAccept(q.id)}
                          >
                            <CheckCircle2 className="h-4 w-4" />
                            Accept Quote
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={acting}
                            onClick={() => void handleReject(q.id)}
                          >
                            <XCircle className="h-4 w-4" />
                            Reject Quote
                          </Button>
                        </div>
                      ) : null}
                    </CardContent>
                  </Card>
                );
              })
            )}
          </div>
        </>
      ) : null}
    </ProfileShell>
  );
}
