import Link from "next/link";
import { ArrowRight, Code2, Layers, ShieldCheck } from "lucide-react";

import { PublicLayout } from "@/components/layouts/public-layout";
import { DesignSystemShowcase } from "@/components/shared/design-system-showcase";
import { SystemStatusCard } from "@/components/shared/system-status";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const portals = [
  {
    href: "/client",
    title: "Client Portal",
    description: "Placeholder workspace for students commissioning academic services.",
    badge: "Client",
  },
  {
    href: "/vendor",
    title: "Vendor Portal",
    description: "Placeholder workspace for verified tutors, editors, and specialists.",
    badge: "Vendor",
  },
  {
    href: "/admin",
    title: "Admin Portal",
    description: "Placeholder workspace for moderation, disputes, and platform governance.",
    badge: "Admin",
  },
];

export default function HomePage() {
  return (
    <PublicLayout>
      {/* Hero */}
      <section className="border-b border-border bg-card">
        <div className="container py-14 sm:py-20">
          <div className="max-w-3xl space-y-6">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="lime">Phase 1 Foundation</Badge>
              <Badge variant="outline" className="font-mono">
                Next.js + FastAPI + PostgreSQL
              </Badge>
            </div>

            <h1 className="text-4xl font-extrabold tracking-tight text-foreground sm:text-5xl">
              Youth-Focused Academic Marketplace{" "}
              <span className="text-primary">Foundation</span>
            </h1>

            <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              A clean, scalable monorepo scaffold with a reusable Deep Navy, Electric Purple, and
              Lime design system, role-ready portal layouts, and a hardened FastAPI health
              integration. No marketplace business modules are implemented yet.
            </p>

            <div className="flex flex-wrap gap-3 pt-1">
              <Button variant="lime" size="lg" asChild>
                <Link href="/client">
                  Explore Portal Shells
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button variant="outline" size="lg" asChild>
                <Link href="/login">Preview Auth Layout</Link>
              </Button>
            </div>
          </div>
        </div>
      </section>

      <div className="container space-y-12 py-12">
        {/* Live Frontend-Backend Health Check */}
        <section className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-xl font-bold tracking-tight">System Connectivity</h2>
            <p className="text-sm text-muted-foreground">
              Live check against the FastAPI health endpoint via the centralized frontend API
              client.
            </p>
          </div>
          <SystemStatusCard />
        </section>

        {/* Architecture Pillars */}
        <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card>
            <CardHeader>
              <Layers className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
              <CardTitle className="text-base">Reusable UI System</CardTitle>
              <CardDescription>
                Shared Radix &amp; Tailwind primitives with dark and light themes built on semantic
                CSS variables.
              </CardDescription>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <ShieldCheck className="mb-2 h-5 w-5 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Security Baseline</CardTitle>
              <CardDescription>
                Environment-only configuration, strict CORS allowlist, security headers, and safe
                error envelopes.
              </CardDescription>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <Code2 className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
              <CardTitle className="text-base">Strict Type Safety</CardTitle>
              <CardDescription>
                Strict TypeScript on the frontend paired with Pydantic v2 validation and SQLAlchemy
                2.x setup on the backend.
              </CardDescription>
            </CardHeader>
          </Card>
        </section>

        {/* Portal Placeholders */}
        <section className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-xl font-bold tracking-tight">Role Portal Shells</h2>
            <p className="text-sm text-muted-foreground">
              All three portals share a single responsive DashboardLayout component.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {portals.map((portal) => (
              <Card key={portal.href} className="flex flex-col justify-between">
                <CardHeader>
                  <Badge variant="secondary" className="w-fit">
                    {portal.badge}
                  </Badge>
                  <CardTitle className="pt-2 text-lg">{portal.title}</CardTitle>
                  <CardDescription>{portal.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <Button variant="outline" size="sm" asChild className="w-full">
                    <Link href={portal.href}>
                      Open Placeholder
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        {/* Interactive Design System Showcase */}
        <section className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-xl font-bold tracking-tight">Design System Showcase</h2>
            <p className="text-sm text-muted-foreground">
              Toggle light and dark themes in the header to inspect contrast and tokens across all
              Phase 1 primitives.
            </p>
          </div>
          <DesignSystemShowcase />
        </section>
      </div>
    </PublicLayout>
  );
}
