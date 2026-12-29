"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertTriangle, Loader2 } from "lucide-react";

import { AuthLayout } from "@/components/layouts/auth-layout";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { authApi, getHomePathForRoles, type PublicRole } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";
import { claimOAuthCallbackAttempt } from "@/lib/oauth/callback-guard";
import { cn } from "@/lib/utils";

function OAuthCallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { setUser } = useAuth();

  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const onboardingParam = searchParams.get("onboarding") === "1";

  const [mode, setMode] = React.useState<"processing" | "onboarding" | "error">(
    onboardingParam ? "onboarding" : code && state ? "processing" : "error"
  );
  const [error, setError] = React.useState<string | null>(
    onboardingParam || (code && state)
      ? null
      : "Missing OAuth authorization parameters. Please try signing in again."
  );
  const [selectedRole, setSelectedRole] = React.useState<PublicRole>("CLIENT");
  const [submitting, setSubmitting] = React.useState(false);
  const attemptedRef = React.useRef<string | null>(null);

  React.useEffect(() => {
    if (onboardingParam || !code || !state) return;
    if (!claimOAuthCallbackAttempt(attemptedRef, code, state)) return;
    let cancelled = false;

    authApi
      .completeGoogleCallback(code, state)
      .then((res) => {
        if (cancelled) return;
        setUser(res.user);
        if (res.requires_onboarding) {
          setMode("onboarding");
          return;
        }
        router.replace(getHomePathForRoles(res.user.roles));
      })
      .catch((err) => {
        if (cancelled) return;
        setMode("error");
        setError(
          err instanceof ApiClientError ? err.message : "Google OAuth authentication failed."
        );
      });

    return () => {
      cancelled = true;
    };
  }, [code, state, onboardingParam, router, setUser]);

  const handleOnboardingSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const res = await authApi.completeOAuthOnboarding(selectedRole);
      setUser(res.user);
      router.replace(getHomePathForRoles(res.user.roles));
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to complete role onboarding."
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (mode === "processing") {
    return (
      <Card>
        <CardContent className="flex items-center justify-center gap-3 py-10 text-sm text-muted-foreground">
          <Loader2 className="h-5 w-5 animate-spin text-primary" aria-hidden="true" />
          Validating your Google sign-in...
        </CardContent>
      </Card>
    );
  }

  if (mode === "error") {
    return (
      <Card className="border-destructive/40">
        <CardHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <CardTitle className="text-base">Sign-in Failed</CardTitle>
          <CardDescription>{error}</CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild className="w-full">
            <Link href="/login">Return to Sign in</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Choose your account role</CardTitle>
        <CardDescription>
          Google sign-in verified. Select how you want to use Acadly. Admin roles cannot be
          self-selected.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            {error}
          </div>
        ) : null}

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {(["CLIENT", "VENDOR"] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setSelectedRole(option)}
              className={cn(
                "rounded-md border px-3 py-3 text-left text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                selectedRole === option
                  ? "border-primary bg-primary/10 text-foreground"
                  : "border-border bg-background text-muted-foreground hover:bg-secondary"
              )}
              aria-pressed={selectedRole === option}
            >
              <span className="block text-sm">{option === "CLIENT" ? "Client" : "Vendor"}</span>
              <span className="mt-0.5 block font-normal text-muted-foreground">
                {option === "CLIENT" ? "Request academic help" : "Offer verified services"}
              </span>
            </button>
          ))}
        </div>

        <Button
          variant="lime"
          className="w-full"
          disabled={submitting}
          onClick={() => void handleOnboardingSubmit()}
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          Continue as {selectedRole === "CLIENT" ? "Client" : "Vendor"}
        </Button>
      </CardContent>
    </Card>
  );
}

export default function AuthCallbackPage() {
  return (
    <AuthLayout
      title="Authentication"
      subtitle="Completing your Google OAuth sign-in and role onboarding."
    >
      <React.Suspense fallback={<div className="h-48 rounded-lg border border-border bg-card" />}>
        <OAuthCallbackContent />
      </React.Suspense>
    </AuthLayout>
  );
}
