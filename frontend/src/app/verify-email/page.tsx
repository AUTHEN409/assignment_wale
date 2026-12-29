"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";

import { AuthLayout } from "@/components/layouts/auth-layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authApi } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [status, setStatus] = React.useState<"idle" | "verifying" | "success" | "error">(
    token ? "verifying" : "idle"
  );
  const [message, setMessage] = React.useState<string>("");
  const [resendEmail, setResendEmail] = React.useState("");
  const [resending, setResending] = React.useState(false);
  const [resendFeedback, setResendFeedback] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!token) return;
    let cancelled = false;
    setStatus("verifying");
    authApi
      .verifyEmail(token)
      .then((res) => {
        if (cancelled) return;
        setStatus("success");
        setMessage(res.message);
      })
      .catch((err) => {
        if (cancelled) return;
        setStatus("error");
        setMessage(
          err instanceof ApiClientError ? err.message : "Email verification failed."
        );
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const handleResend = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setResendFeedback(null);
    setResending(true);
    try {
      const res = await authApi.resendVerification(resendEmail.trim());
      setResendFeedback(res.message);
    } catch (err) {
      setResendFeedback(
        err instanceof ApiClientError ? err.message : "Unable to resend verification email."
      );
    } finally {
      setResending(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Email Verification</CardTitle>
        <CardDescription>Confirm your email address to complete account security.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {status === "verifying" ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Verifying your token...
          </div>
        ) : null}

        {status === "success" ? (
          <div className="space-y-3">
            <div
              role="status"
              className="flex items-start gap-2 rounded-md border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-foreground"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
              <span>{message}</span>
            </div>
            <Button className="w-full" asChild>
              <Link href="/login">Continue to sign in</Link>
            </Button>
          </div>
        ) : null}

        {status === "error" ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{message}</span>
          </div>
        ) : null}

        {status !== "success" ? (
          <form
            onSubmit={(e) => void handleResend(e)}
            className="space-y-3 border-t border-border pt-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="resend-email">Resend verification link</Label>
              <Input
                id="resend-email"
                type="email"
                required
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder="you@university.edu"
              />
            </div>
            <Button type="submit" variant="outline" className="w-full" disabled={resending}>
              {resending ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              Resend email
            </Button>
            {resendFeedback ? (
              <p className="text-xs text-muted-foreground" role="status">
                {resendFeedback}
              </p>
            ) : null}
          </form>
        ) : null}
      </CardContent>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <AuthLayout title="Verify email" subtitle="Single-use token email verification workflow.">
      <React.Suspense fallback={<div className="h-64 rounded-lg border border-border bg-card" />}>
        <VerifyEmailContent />
      </React.Suspense>
    </AuthLayout>
  );
}
