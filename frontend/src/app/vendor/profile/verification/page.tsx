"use client";

import * as React from "react";
import { AlertTriangle, Loader2, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

import { CompletionCard } from "@/components/profiles/completion-card";
import { ProfileShell } from "@/components/profiles/profile-shell";
import { VendorStatusBadge } from "@/components/profiles/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  vendorProfileApi,
  type ProfileCompletion,
  type VendorVerificationStatus,
} from "@/lib/api/profiles";

export default function VendorVerificationPage() {
  const [statusData, setStatusData] = React.useState<VendorVerificationStatus | null>(null);
  const [completion, setCompletion] = React.useState<ProfileCompletion | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [submitting, setSubmitting] = React.useState(false);

  const load = React.useCallback(async () => {
    try {
      const [s, c] = await Promise.all([
        vendorProfileApi.verificationStatus(),
        vendorProfileApi.completion(),
      ]);
      setStatusData(s);
      setCompletion(c);
    } catch {
      toast.error("Create your vendor profile first to view verification status.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = async () => {
    setSubmitting(true);
    try {
      const updated = await vendorProfileApi.submitVerification();
      setStatusData(updated);
      toast.success("Profile submitted for admin verification");
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const canSubmit =
    statusData &&
    statusData.is_complete &&
    ["DRAFT", "INCOMPLETE", "REJECTED"].includes(statusData.status);

  return (
    <ProfileShell portal="vendor" pageTitle="Vendor Verification">
      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : statusData ? (
        <>
          <Card>
            <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-primary" />
                  <CardTitle className="text-base">Verification Status</CardTitle>
                  <VendorStatusBadge status={statusData.status} />
                </div>
                <CardDescription>
                  Only platform administrators can verify, reject, or suspend vendor profiles.
                </CardDescription>
              </div>
              <Button
                variant="lime"
                disabled={!canSubmit || submitting}
                onClick={() => void handleSubmit()}
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                {statusData.status === "REJECTED" ? "Resubmit for Verification" : "Submit for Verification"}
              </Button>
            </CardHeader>
            {statusData.rejection_reason ? (
              <CardContent>
                <div className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <p className="font-semibold">Reason:</p>
                    <p>{statusData.rejection_reason}</p>
                  </div>
                </div>
              </CardContent>
            ) : null}
          </Card>

          {completion ? <CompletionCard completion={completion} /> : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Verification Audit History</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {statusData.logs.length ? (
                statusData.logs.map((log) => (
                  <div key={log.id} className="rounded-md border border-border p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{log.action}</span>
                      <span className="font-mono text-muted-foreground">
                        {new Date(log.created_at).toISOString().replace("T", " ").slice(0, 19)} UTC
                      </span>
                    </div>
                    <p className="mt-1 text-muted-foreground">
                      {log.previous_status} → {log.new_status}
                      {log.reason ? ` · Reason: ${log.reason}` : ""}
                    </p>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No verification events recorded yet.</p>
              )}
            </CardContent>
          </Card>
        </>
      ) : null}
    </ProfileShell>
  );
}
