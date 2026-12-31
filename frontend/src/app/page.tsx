import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Languages,
  MapPin,
  MessageSquareLock,
  ShieldCheck,
  Wallet,
} from "lucide-react";

import { PublicLayout } from "@/components/layouts/public-layout";
import { AnnouncementsBanner } from "@/components/shared/announcements-banner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const workflowSteps = [
  {
    step: "01",
    title: "Browse Verified Writers",
    description:
      "Search academic-support writers by subject, work mode (digital or handwritten), availability, and language (Hindi or English).",
  },
  {
    step: "02",
    title: "Request a Quotation",
    description:
      "Share your requirements, deadline, Indore service address, and required writing language to receive a transparent quote.",
  },
  {
    step: "03",
    title: "Pay Manually & Track",
    description:
      "All payments go directly to the platform via configured manual methods (UPI, bank transfer, or cash) and are independently verified by an admin.",
  },
  {
    step: "04",
    title: "Deliver, Chat & Review",
    description:
      "Collaborate inside order-linked private channels, review delivered work, and leave a verified rating after completion.",
  },
];

const features = [
  {
    icon: MapPin,
    title: "Indore Service Area",
    description:
      "Operations are currently focused on Indore, Madhya Pradesh, with server-side service-area validation for quotation requests.",
  },
  {
    icon: Languages,
    title: "Hindi & English Matching",
    description:
      "Every new assignment specifies Hindi or English and is matched only to writers who configure that supported language.",
  },
  {
    icon: Wallet,
    title: "Admin-Verified Manual Payments",
    description:
      "No unverified automatic charges. Clients pay the platform manually and submit proof; only admin verification marks a payment received.",
  },
  {
    icon: MessageSquareLock,
    title: "Protected Order Messaging",
    description:
      "Each order provides isolated group and private admin channels with validated file uploads and strict role-based access control.",
  },
  {
    icon: ShieldCheck,
    title: "Double-Entry Accounting",
    description:
      "Verified payments, platform commissions, writer payouts, and manual refunds are tracked in an immutable double-entry ledger.",
  },
  {
    icon: CheckCircle2,
    title: "Verified-Order Reviews",
    description:
      "Ratings appear only from clients who completed an order. No fabricated testimonials, fake stars, or placeholder scores.",
  },
];

export default function HomePage() {
  return (
    <PublicLayout>
      <section className="border-b border-border bg-card">
        <div className="container py-14 sm:py-20">
          <div className="max-w-3xl space-y-6">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="lime">Indore, Madhya Pradesh</Badge>
              <Badge variant="outline">Hindi &amp; English Support</Badge>
              <Badge variant="outline">Manual Payment Verification</Badge>
            </div>

            <h1 className="text-4xl font-extrabold tracking-tight text-foreground sm:text-5xl">
              Transparent academic-support workflows for{" "}
              <span className="text-primary">students and writers</span>
            </h1>

            <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              Assignment Wale connects clients in Indore with writers for tutoring, editing,
              proofreading, formatting, typing, and transcription — backed by explicit quotations,
              order-linked chat, admin-verified manual payments, and completed-order reviews.
            </p>

            <div className="flex flex-wrap gap-3 pt-1">
              <Button variant="lime" size="lg" asChild>
                <Link href="/writers">
                  Find Writers
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              <Button variant="outline" size="lg" asChild>
                <Link href="/register">Create Account</Link>
              </Button>
              <Button variant="ghost" size="lg" asChild>
                <Link href="/login">Sign In</Link>
              </Button>
            </div>
          </div>
        </div>
      </section>

      <div className="container space-y-14 py-12">
        <AnnouncementsBanner />

        <section className="space-y-6">
          <div className="space-y-1">
            <h2 className="text-2xl font-bold tracking-tight">How It Works</h2>
            <p className="text-sm text-muted-foreground">
              Four clear steps from quotation to verified completion.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            {workflowSteps.map((item) => (
              <Card key={item.step}>
                <CardHeader className="space-y-2">
                  <span className="font-mono text-xs font-semibold text-primary">
                    STEP {item.step}
                  </span>
                  <CardTitle className="text-base">{item.title}</CardTitle>
                  <CardDescription className="text-sm leading-relaxed">
                    {item.description}
                  </CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </section>

        <section className="space-y-6">
          <div className="space-y-1">
            <h2 className="text-2xl font-bold tracking-tight">Platform Safeguards</h2>
            <p className="text-sm text-muted-foreground">
              Built around explicit backend authorization, manual payment verification, and
              language matching.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {features.map((feat) => {
              const Icon = feat.icon;
              return (
                <Card key={feat.title}>
                  <CardHeader>
                    <Icon className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
                    <CardTitle className="text-base">{feat.title}</CardTitle>
                    <CardDescription className="leading-relaxed">
                      {feat.description}
                    </CardDescription>
                  </CardHeader>
                </Card>
              );
            })}
          </div>
        </section>

        <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card>
            <CardHeader>
              <Badge variant="outline" className="w-fit">
                For Clients
              </Badge>
              <CardTitle className="pt-2 text-lg">Client Portal</CardTitle>
              <CardDescription>
                Request quotes, track orders, submit manual payment references, request refunds, and
                review completed orders.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button variant="outline" size="sm" asChild>
                <Link href="/client">
                  Open Client Portal
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <Badge variant="outline" className="w-fit">
                For Writers
              </Badge>
              <CardTitle className="pt-2 text-lg">Writer Portal</CardTitle>
              <CardDescription>
                Manage your profile, Hindi/English languages, pricing, workload capacity, active
                orders, and payout history.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button variant="outline" size="sm" asChild>
                <Link href="/vendor">
                  Open Writer Portal
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <Badge variant="outline" className="w-fit">
                Operations
              </Badge>
              <CardTitle className="pt-2 text-lg">Admin Portal</CardTitle>
              <CardDescription>
                Verify writers and manual payments, manage payouts, refunds, moderation reports, and
                platform analytics.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button variant="outline" size="sm" asChild>
                <Link href="/admin">
                  Open Admin Portal
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </CardContent>
          </Card>
        </section>
      </div>
    </PublicLayout>
  );
}
