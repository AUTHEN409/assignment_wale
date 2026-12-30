"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowRight, FileText, Plus } from "lucide-react";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { formatMoney, pricingApi, type QuotationRequest } from "@/lib/api/pricing";

export default function ClientQuotationsPage() {
  const [requests, setRequests] = React.useState<QuotationRequest[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    pricingApi
      .listClientQuotations()
      .then(setRequests)
      .catch(() => setError("Unable to load your quotation requests."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <ProfileShell portal="client" pageTitle="My Quotation Requests">
      <div className="flex justify-end">
        <Button variant="lime" asChild>
          <Link href="/client/quotations/new">
            <Plus className="h-4 w-4" />
            Request New Quotation
          </Link>
        </Button>
      </div>

      {loading ? <Skeleton className="h-64 w-full" /> : null}
      {error ? (
        <Card className="border-destructive/40">
          <CardContent className="p-4 text-sm text-destructive">{error}</CardContent>
        </Card>
      ) : null}

      {!loading && !error && requests.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No quotation requests yet"
          description="Browse writers in the marketplace and request a custom price quote."
          action={
            <Button variant="outline" asChild>
              <Link href="/writers">Find Writers</Link>
            </Button>
          }
        />
      ) : null}

      <div className="space-y-3">
        {requests.map((req) => {
          const latest = req.quotations[0];
          return (
            <Card key={req.id}>
              <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{req.title}</p>
                    <Badge variant={req.status === "ACCEPTED" ? "success" : "secondary"}>
                      {req.status}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Writer: {req.vendor_display_name || "Vendor"} · {req.service_name} ·{" "}
                    {req.work_mode} · {req.complexity_level}
                  </p>
                  {latest ? (
                    <p className="font-mono text-xs text-primary">
                      Latest Quote v{latest.version_number}:{" "}
                      {formatMoney(latest.client_total_payable, latest.currency)} ({latest.status})
                    </p>
                  ) : null}
                </div>
                <Button variant="outline" size="sm" asChild>
                  <Link href={`/client/quotations/${req.id}`}>
                    View Details
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </ProfileShell>
  );
}
