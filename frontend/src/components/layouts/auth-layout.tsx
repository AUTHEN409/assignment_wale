import * as React from "react";
import Link from "next/link";
import { ArrowLeft, ShieldCheck } from "lucide-react";

import { BrandLogo } from "@/components/shared/brand-logo";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { Badge } from "@/components/ui/badge";

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}

export function AuthLayout({ title, subtitle, children }: AuthLayoutProps) {
  return (
    <div className="grid min-h-screen grid-cols-1 bg-background lg:grid-cols-12">
      {/* Brand Panel (Deep Navy + Electric Purple + Lime accents) */}
      <aside className="relative hidden flex-col justify-between bg-navy-900 p-10 text-slate-100 lg:col-span-5 lg:flex">
        <div className="flex items-center justify-between">
          <span className="inline-flex items-center gap-2.5">
            <span className="h-3 w-3 rounded-full bg-accent" aria-hidden="true" />
            <span className="text-lg font-extrabold tracking-tight">Acadly</span>
          </span>
          <Badge variant="lime">Phase 1</Badge>
        </div>

        <div className="space-y-5">
          <h2 className="text-3xl font-extrabold leading-tight tracking-tight">
            Built for focus.
            <br />
            <span className="text-accent">Engineered for trust.</span>
          </h2>
          <p className="max-w-sm text-sm leading-relaxed text-slate-300">
            This authentication layout is a Phase 1 UI placeholder. Real credential handling,
            JWT/session management, and RBAC are scheduled for a later approved phase.
          </p>
        </div>

        <div className="flex items-center gap-2.5 rounded-lg border border-navy-700 bg-navy-800/80 p-4 text-xs text-slate-300">
          <ShieldCheck className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span>No fake authentication is active. Forms are intentionally read-only previews.</span>
        </div>
      </aside>

      {/* Form Column */}
      <div className="flex flex-col lg:col-span-7">
        <header className="flex h-16 items-center justify-between px-6 sm:px-10">
          <Link
            href="/"
            className="focus-ring inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to home
          </Link>
          <div className="flex items-center gap-3">
            <div className="lg:hidden">
              <BrandLogo />
            </div>
            <ThemeToggle />
          </div>
        </header>

        <main className="flex flex-1 items-center justify-center px-6 py-10 sm:px-10">
          <div className="w-full max-w-md space-y-6">
            <div className="space-y-1.5">
              <h1 className="text-2xl font-extrabold tracking-tight text-foreground">{title}</h1>
              <p className="text-sm text-muted-foreground">{subtitle}</p>
            </div>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
