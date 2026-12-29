"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ShieldAlert } from "lucide-react";

import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { authApi, getHomePathForRoles, type UserRole } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";

interface RoleGuardProps {
  requiredRole: UserRole;
  children: React.ReactNode;
}

export function RoleGuard({ requiredRole, children }: RoleGuardProps) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [backendCheck, setBackendCheck] = React.useState<
    "idle" | "checking" | "allowed" | "forbidden" | "unauthenticated"
  >("idle");

  React.useEffect(() => {
    if (loading) return;

    if (!user) {
      const nextParam = encodeURIComponent(pathname || "/");
      router.replace(`/login?next=${nextParam}`);
      return;
    }

    if (!user.onboarding_completed || user.roles.length === 0) {
      router.replace("/auth/callback?onboarding=1");
      return;
    }

    if (!user.roles.includes(requiredRole)) {
      setBackendCheck("forbidden");
      return;
    }

    let cancelled = false;
    const portalKey = requiredRole.toLowerCase() as "client" | "vendor" | "admin";
    setBackendCheck("checking");

    authApi
      .checkPortalAccess(portalKey)
      .then(() => {
        if (!cancelled) setBackendCheck("allowed");
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.status === 401) {
          setBackendCheck("unauthenticated");
          router.replace(`/login?next=${encodeURIComponent(pathname || "/")}`);
          return;
        }
        setBackendCheck("forbidden");
      });

    return () => {
      cancelled = true;
    };
  }, [loading, user, requiredRole, pathname, router]);

  if (loading || backendCheck === "idle" || backendCheck === "checking") {
    return (
      <div className="container max-w-4xl space-y-4 py-12" aria-busy="true">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }

  if (backendCheck === "forbidden" && user) {
    const homePath = getHomePathForRoles(user.roles);
    return (
      <div className="flex min-h-[60vh] items-center justify-center p-6">
        <Card className="w-full max-w-md border-destructive/40">
          <CardHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle>403 — Access Denied</CardTitle>
            <CardDescription>
              Your account ({user.email}) does not have the <strong>{requiredRole}</strong> role
              required to view this portal.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button asChild>
              <Link href={homePath}>Go to my portal</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href="/">Return home</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!user || backendCheck !== "allowed") {
    return null;
  }

  return <>{children}</>;
}
