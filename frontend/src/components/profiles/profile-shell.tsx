"use client";

import * as React from "react";
import { usePathname } from "next/navigation";

import { RoleGuard } from "@/components/auth/role-guard";
import { DashboardLayout, type PortalKey } from "@/components/layouts/dashboard-layout";
import { AnnouncementsBanner } from "@/components/shared/announcements-banner";
import type { UserRole } from "@/lib/api/auth";

interface ProfileShellProps {
  portal: PortalKey;
  pageTitle: string;
  children: React.ReactNode;
}

export function ProfileShell({ portal, pageTitle, children }: ProfileShellProps) {
  const pathname = usePathname();
  const requiredRole = portal.toUpperCase() as UserRole;

  const navItems =
    portal === "client"
      ? [
          { label: "Overview", href: "/client", icon: "dashboard" as const, active: pathname === "/client" },
          { label: "My Profile", href: "/client/profile", icon: "users" as const, active: pathname === "/client/profile" },
          { label: "Edit Profile", href: "/client/profile/edit", icon: "orders" as const, active: pathname === "/client/profile/edit" },
          { label: "Quotations", href: "/client/quotations", icon: "orders" as const, active: pathname.startsWith("/client/quotations") },
          { label: "Orders", href: "/client/orders", icon: "orders" as const, active: pathname.startsWith("/client/orders") },
          { label: "Payments", href: "/client/payments", icon: "orders" as const, active: pathname.startsWith("/client/payments") },
          { label: "Analytics", href: "/client/analytics", icon: "dashboard" as const, active: pathname.startsWith("/client/analytics") },
          { label: "Find Writers", href: "/writers", icon: "users" as const, active: false },
        ]
      : portal === "vendor"
        ? [
            { label: "Overview", href: "/vendor", icon: "dashboard" as const, active: pathname === "/vendor" },
            { label: "Vendor Profile", href: "/vendor/profile", icon: "users" as const, active: pathname === "/vendor/profile" },
            { label: "Edit Details", href: "/vendor/profile/edit", icon: "orders" as const, active: pathname === "/vendor/profile/edit" },
            { label: "Education", href: "/vendor/profile/education", icon: "orders" as const, active: pathname === "/vendor/profile/education" },
            { label: "Portfolio", href: "/vendor/profile/portfolio", icon: "orders" as const, active: pathname === "/vendor/profile/portfolio" },
            { label: "Work Samples", href: "/vendor/profile/samples", icon: "orders" as const, active: pathname === "/vendor/profile/samples" },
            { label: "Availability", href: "/vendor/profile/availability", icon: "orders" as const, active: pathname === "/vendor/profile/availability" },
            { label: "Visibility", href: "/vendor/profile/visibility", icon: "orders" as const, active: pathname === "/vendor/profile/visibility" },
            { label: "Pricing", href: "/vendor/pricing", icon: "orders" as const, active: pathname === "/vendor/pricing" },
            { label: "Quotations", href: "/vendor/quotations", icon: "orders" as const, active: pathname === "/vendor/quotations" },
            { label: "Orders", href: "/vendor/orders", icon: "orders" as const, active: pathname.startsWith("/vendor/orders") },
            { label: "Earnings", href: "/vendor/earnings", icon: "orders" as const, active: pathname.startsWith("/vendor/earnings") },
            { label: "Analytics", href: "/vendor/analytics", icon: "dashboard" as const, active: pathname.startsWith("/vendor/analytics") },
            { label: "Verification", href: "/vendor/profile/verification", icon: "shield" as const, active: pathname === "/vendor/profile/verification" },
          ]
        : [
            { label: "Overview", href: "/admin", icon: "dashboard" as const, active: pathname === "/admin" },
            { label: "Users & Clients", href: "/admin/users", icon: "users" as const, active: pathname.startsWith("/admin/users") },
            { label: "Verifications", href: "/admin/verifications", icon: "shield" as const, active: pathname.startsWith("/admin/verifications") },
            { label: "Orders", href: "/admin/orders", icon: "orders" as const, active: pathname.startsWith("/admin/orders") },
            { label: "Payments", href: "/admin/payments", icon: "shield" as const, active: pathname.startsWith("/admin/payments") },
            { label: "Finance", href: "/admin/finance", icon: "shield" as const, active: pathname.startsWith("/admin/finance") },
            { label: "Analytics", href: "/admin/analytics", icon: "dashboard" as const, active: pathname.startsWith("/admin/analytics") },
            { label: "Moderation", href: "/admin/moderation", icon: "shield" as const, active: pathname.startsWith("/admin/moderation") },
            { label: "Service Areas", href: "/admin/service-areas", icon: "orders" as const, active: pathname.startsWith("/admin/service-areas") },
            { label: "Pricing Policies", href: "/admin/pricing", icon: "shield" as const, active: pathname === "/admin/pricing" },
            { label: "Settings", href: "/admin/settings", icon: "shield" as const, active: pathname.startsWith("/admin/settings") },
            { label: "Audit Logs", href: "/admin/audit-logs", icon: "shield" as const, active: pathname.startsWith("/admin/audit-logs") },
          ];

  return (
    <RoleGuard requiredRole={requiredRole}>
      <DashboardLayout
        portal={portal}
        portalLabel={
          portal === "client"
            ? "Client Portal"
            : portal === "vendor"
              ? "Vendor Portal"
              : "Admin Portal"
        }
        pageTitle={pageTitle}
        navItems={navItems}
      >
        <div className="mx-auto max-w-5xl space-y-6">
          {portal === "client" || portal === "vendor" ? <AnnouncementsBanner /> : null}
          {children}
        </div>
      </DashboardLayout>
    </RoleGuard>
  );
}
