import Link from "next/link";

import { AuthLayout } from "@/components/layouts/auth-layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function LoginPage() {
  return (
    <AuthLayout
      title="Sign in"
      subtitle="Placeholder authentication screen for the Phase 1 foundation."
    >
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="text-base">Account Access</CardTitle>
            <Badge variant="warning">UI Placeholder</Badge>
          </div>
          <CardDescription>
            Authentication logic is intentionally disabled in Phase 1. No credentials are submitted
            or stored.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="login-email">Email</Label>
            <Input id="login-email" type="email" placeholder="you@university.edu" disabled />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="login-password">Password</Label>
            <Input id="login-password" type="password" placeholder="••••••••" disabled />
          </div>
          <Button className="w-full" disabled>
            Sign in (Enabled in Phase 2+)
          </Button>
          <p className="text-center text-xs text-muted-foreground">
            Need an account shell?{" "}
            <Link href="/register" className="font-semibold text-primary hover:underline">
              Preview registration
            </Link>
          </p>
        </CardContent>
      </Card>
    </AuthLayout>
  );
}
