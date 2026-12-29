"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Bell,
  Briefcase,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  User,
  Users,
  X,
} from "lucide-react";

import { useAuth } from "@/components/providers/auth-provider";
import { cn } from "@/lib/utils";
import { BrandLogo } from "@/components/shared/brand-logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export type PortalKey = "client" | "vendor" | "admin";

interface NavItem {
  label: string;
  href: string;
  icon: "dashboard" | "orders" | "users" | "shield";
  active?: boolean;
  disabled?: boolean;
}

const iconMap = {
  dashboard: LayoutDashboard,
  orders: Briefcase,
  users: Users,
  shield: Shield,
};

interface DashboardLayoutProps {
  portal: PortalKey;
  portalLabel: string;
  pageTitle: string;
  navItems: NavItem[];
  children: React.ReactNode;
}

const portalLinks: { key: PortalKey; label: string; href: string }[] = [
  { key: "client", label: "Client Portal", href: "/client" },
  { key: "vendor", label: "Vendor Portal", href: "/vendor" },
  { key: "admin", label: "Admin Portal", href: "/admin" },
];

export function DashboardLayout({
  portal,
  portalLabel,
  pageTitle,
  navItems,
  children,
}: DashboardLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = React.useState(false);
  const { user, logout } = useAuth();
  const router = useRouter();

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          <BrandLogo />
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="px-2">
          <Badge variant="lime" className="uppercase tracking-wider">
            {portalLabel}
          </Badge>
        </div>

        <nav aria-label={`${portalLabel} navigation`} className="space-y-1">
          {navItems.map((item) => {
            const Icon = iconMap[item.icon];
            if (item.disabled) {
              return (
                <div
                  key={item.label}
                  className="flex cursor-not-allowed items-center justify-between rounded-md px-3 py-2 text-sm text-muted-foreground/70"
                  aria-disabled="true"
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    {item.label}
                  </span>
                  <span className="font-mono text-[10px] uppercase">Soon</span>
                </div>
              );
            }
            return (
              <Link
                key={item.label}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  item.active
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2 border-t border-border pt-4">
        <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
          Switch Portal Preview
        </p>
        <div className="space-y-1">
          {portalLinks.map((p) => (
            <Link
              key={p.key}
              href={p.href}
              onClick={() => setSidebarOpen(false)}
              className={cn(
                "block rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                p.key === portal
                  ? "bg-secondary text-foreground"
                  : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
              )}
            >
              {p.label}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-border bg-card lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile Sidebar Overlay */}
      {sidebarOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/60"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-border bg-card shadow-xl">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main Column */}
      <div className="flex flex-1 flex-col overflow-x-hidden">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-card px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="icon"
              className="lg:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation sidebar"
            >
              <Menu className="h-4 w-4" />
            </Button>
            <div>
              <h1 className="text-base font-bold tracking-tight sm:text-lg">{pageTitle}</h1>
              <p className="hidden text-xs text-muted-foreground sm:block">
                Foundation placeholder workspace — no live data connected
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <ThemeToggle />

            {/* Notification placeholder */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="icon" aria-label="Notifications placeholder">
                  <Bell className="h-4 w-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-64">
                <DropdownMenuLabel>Notifications (Placeholder)</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <div className="px-2.5 py-4 text-center text-xs text-muted-foreground">
                  Real-time notifications will be enabled in a future phase.
                </div>
              </DropdownMenuContent>
            </DropdownMenu>

            {/* User menu */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" className="h-9 gap-2 px-2">
                  <Avatar className="h-7 w-7">
                    <AvatarFallback>
                      <User className="h-3.5 w-3.5" aria-hidden="true" />
                    </AvatarFallback>
                  </Avatar>
                  <span className="hidden text-sm font-medium sm:inline">
                    {user?.full_name ?? "Account"}
                  </span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuLabel className="space-y-0.5">
                  <p className="text-xs font-semibold text-foreground">
                    {user?.full_name ?? portalLabel}
                  </p>
                  {user?.email ? (
                    <p className="text-[11px] font-normal text-muted-foreground">{user.email}</p>
                  ) : null}
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem asChild>
                  <Link href="/">Return to Public Site</Link>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => void handleLogout()}>
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  Sign out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
