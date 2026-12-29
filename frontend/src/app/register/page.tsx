import Link from "next/link";

import { AuthLayout } from "@/components/layouts/auth-layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function RegisterPage() {
  return (
    <AuthLayout
      title="Create account"
      subtitle="Placeholder registration screen for the Phase 1 foundation."
    >
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="text-base">Join Acadly</CardTitle>
            <Badge variant="warning">UI Placeholder</Badge>
          </div>
          <CardDescription>
            User onboarding, email verification, and role assignment are deferred to Phase 2+.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="register-name">Full Name</Label>
            <Input id="register-name" type="text" placeholder="Alex Rivera" disabled />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="register-email">Email</Label>
            <Input id="register-email" type="email" placeholder="you@university.edu" disabled />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="register-password">Password</Label>
            <Input id="register-password" type="password" placeholder="••••••••" disabled />
          </div>
          <Button variant="lime" className="w-full" disabled>
            Create Account (Enabled in Phase 2+)
          </Button>
          <p className="text-center text-xs text-muted-foreground">
            Already viewing the login shell?{" "}
            <Link href="/login" className="font-semibold text-primary hover:underline">
              Back to sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </AuthLayout>
  );
}
