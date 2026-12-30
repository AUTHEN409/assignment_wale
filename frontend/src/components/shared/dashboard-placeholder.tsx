import { Layers } from "lucide-react";

import { RoleGuard } from "@/components/auth/role-guard";
import {
  DashboardLayout,
  type PortalKey,
} from "@/components/layouts/dashboard-layout";
import { SystemStatusCard } from "@/components/shared/system-status";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { UserRole } from "@/lib/api/auth";

interface DashboardPlaceholderProps {
  portal: PortalKey;
  portalLabel: string;
  pageTitle: string;
  description: string;
  plannedModules: string[];
}

export function DashboardPlaceholder({
  portal,
  portalLabel,
  pageTitle,
  description,
  plannedModules,
}: DashboardPlaceholderProps) {
  const navItems =
    portal === "client"
      ? [
          { label: "Overview", href: "/client", icon: "dashboard" as const, active: true },
          { label: "My Profile", href: "/client/profile", icon: "users" as const },
          { label: "Edit Profile", href: "/client/profile/edit", icon: "orders" as const },
          { label: "Quotations", href: "/client/quotations", icon: "orders" as const },
          { label: "Orders", href: "/client/orders", icon: "orders" as const },
        ]
      : portal === "vendor"
        ? [
            { label: "Overview", href: "/vendor", icon: "dashboard" as const, active: true },
            { label: "Vendor Profile", href: "/vendor/profile", icon: "users" as const },
            { label: "Pricing", href: "/vendor/pricing", icon: "orders" as const },
            { label: "Quotations", href: "/vendor/quotations", icon: "orders" as const },
            { label: "Orders", href: "/vendor/orders", icon: "orders" as const },
            { label: "Verification", href: "/vendor/profile/verification", icon: "shield" as const },
          ]
        : [
            { label: "Overview", href: "/admin", icon: "dashboard" as const, active: true },
            { label: "Orders", href: "/admin/orders", icon: "orders" as const },
            { label: "Pricing Policies", href: "/admin/pricing", icon: "shield" as const },
          ];

  const requiredRole = portal.toUpperCase() as UserRole;

  return (
    <RoleGuard requiredRole={requiredRole}>
      <DashboardLayout
        portal={portal}
        portalLabel={portalLabel}
        pageTitle={pageTitle}
        navItems={navItems}
      >
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {plannedModules.map((moduleName, index) => (
              <Card key={moduleName}>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardDescription className="font-mono text-xs">
                      MOD-0{index + 1}
                    </CardDescription>
                    <Badge variant="outline">Phase 3+</Badge>
                  </div>
                  <CardTitle className="text-base">{moduleName}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">
                    Reserved slot in the shared dashboard architecture. Not yet implemented.
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>

          <EmptyState
            icon={Layers}
            title={`${portalLabel} Access Verified`}
            description={description}
          />

          <SystemStatusCard />
        </div>
      </DashboardLayout>
    </RoleGuard>
  );
}
