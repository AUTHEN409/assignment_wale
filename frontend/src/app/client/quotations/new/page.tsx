"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Calculator, Loader2, MapPin, Navigation } from "lucide-react";
import { toast } from "sonner";

import { ProfileShell } from "@/components/profiles/profile-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiClientError } from "@/lib/api/client";
import {
  formatMoney,
  pricingApi,
  type ComplexityLevel,
  type PriceEstimate,
  type RequestWorkMode,
  type ServiceCategory,
} from "@/lib/api/pricing";
import { writersApi, type PublicWriterCard } from "@/lib/api/writers";

function NewQuotationForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const presetVendor = searchParams.get("vendor_id") || "";

  const [writers, setWriters] = React.useState<PublicWriterCard[]>([]);
  const [services, setServices] = React.useState<ServiceCategory[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [estimating, setEstimating] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [estimate, setEstimate] = React.useState<PriceEstimate | null>(null);

  const defaultDeadline = React.useMemo(() => {
    const d = new Date(Date.now() + 5 * 24 * 3600 * 1000);
    return d.toISOString().slice(0, 16);
  }, []);

  const [form, setForm] = React.useState({
    vendor_id: presetVendor,
    service_category_id: "",
    title: "",
    subject: "",
    work_mode: "DIGITAL" as RequestWorkMode,
    page_count: "5",
    word_count: "",
    estimated_hours: "",
    complexity_level: "INTERMEDIATE" as ComplexityLevel,
    deadline_at: defaultDeadline,
    writing_language: "" as "" | "HINDI" | "ENGLISH",
    additional_instructions: "",
    service_address: "",
    service_city: "Indore",
    service_state: "Madhya Pradesh",
    service_pin_code: "",
    service_landmark: "",
    service_latitude: null as number | null,
    service_longitude: null as number | null,
  });
  const [locating, setLocating] = React.useState(false);

  const handleUseLocation = () => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      toast.error("Browser geolocation is unavailable. Enter your Indore address manually.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((prev) => ({
          ...prev,
          service_latitude: Number(pos.coords.latitude.toFixed(6)),
          service_longitude: Number(pos.coords.longitude.toFixed(6)),
        }));
        toast.success("Coordinates attached. Enter your exact street address and PIN below.");
        setLocating(false);
      },
      () => {
        toast.error("Location permission denied or timed out. Manual entry remains available.");
        setLocating(false);
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
    );
  };

  React.useEffect(() => {
    Promise.all([writersApi.list({ page_size: 48 }), pricingApi.listServices()])
      .then(([wPage, svcs]) => {
        setWriters(wPage.items);
        setServices(svcs);
        setForm((prev) => ({
          ...prev,
          vendor_id: prev.vendor_id || wPage.items[0]?.vendor_id || "",
          service_category_id: prev.service_category_id || svcs[0]?.id || "",
        }));
      })
      .finally(() => setLoading(false));
  }, []);

  const handleEstimate = async () => {
    if (!form.vendor_id || !form.service_category_id) return;
    setEstimating(true);
    setEstimate(null);
    try {
      const res = await pricingApi.estimate({
        vendor_id: form.vendor_id,
        service_category_id: form.service_category_id,
        work_mode: form.work_mode,
        page_count: form.page_count ? Number(form.page_count) : null,
        word_count: form.word_count ? Number(form.word_count) : null,
        estimated_hours: form.estimated_hours || null,
        complexity_level: form.complexity_level,
        deadline_at: new Date(form.deadline_at).toISOString(),
      });
      setEstimate(res);
    } catch (err) {
      toast.error(
        err instanceof ApiClientError
          ? err.message
          : "No instant estimate available; you can still request a custom quotation."
      );
    } finally {
      setEstimating(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.writing_language) {
      toast.error("Please select a writing language (Hindi or English).");
      return;
    }
    setSubmitting(true);
    try {
      const created = await pricingApi.createQuotationRequest({
        vendor_id: form.vendor_id,
        service_category_id: form.service_category_id,
        title: form.title.trim(),
        subject: form.subject.trim() || null,
        work_mode: form.work_mode,
        page_count: form.page_count ? Number(form.page_count) : null,
        word_count: form.word_count ? Number(form.word_count) : null,
        estimated_hours: form.estimated_hours || null,
        complexity_level: form.complexity_level,
        deadline_at: new Date(form.deadline_at).toISOString(),
        writing_language: form.writing_language,
        additional_instructions: form.additional_instructions.trim() || null,
        service_address: form.service_address.trim(),
        service_city: form.service_city.trim(),
        service_state: form.service_state.trim(),
        service_pin_code: form.service_pin_code.trim(),
        service_landmark: form.service_landmark.trim() || null,
        service_latitude: form.service_latitude,
        service_longitude: form.service_longitude,
      });
      toast.success("Quotation request submitted");
      router.push(`/client/quotations/${created.id}`);
    } catch (err) {
      toast.error(err instanceof ApiClientError ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <Skeleton className="h-96 w-full" />;

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Request a Quotation</CardTitle>
          <CardDescription>
            Estimates are calculated strictly on the backend using Decimal precision.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="qr-vendor">Writer *</Label>
            <select
              id="qr-vendor"
              required
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={form.vendor_id}
              onChange={(e) => setForm({ ...form, vendor_id: e.target.value })}
            >
              {writers.map((w) => (
                <option key={w.vendor_id} value={w.vendor_id}>
                  {w.display_name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-service">Service *</Label>
            <select
              id="qr-service"
              required
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={form.service_category_id}
              onChange={(e) => setForm({ ...form, service_category_id: e.target.value })}
            >
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="qr-title">Assignment Title *</Label>
            <Input
              id="qr-title"
              required
              minLength={3}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g. Organic Chemistry Lab Report Formatting"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-subject">Subject</Label>
            <Input
              id="qr-subject"
              value={form.subject}
              onChange={(e) => setForm({ ...form, subject: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-mode">Work Mode</Label>
            <select
              id="qr-mode"
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={form.work_mode}
              onChange={(e) => setForm({ ...form, work_mode: e.target.value as RequestWorkMode })}
            >
              <option value="DIGITAL">Digital</option>
              <option value="HANDWRITTEN">Handwritten</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-language">Writing Language *</Label>
            <select
              id="qr-language"
              required
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={form.writing_language}
              onChange={(e) =>
                setForm({
                  ...form,
                  writing_language: e.target.value as "" | "HINDI" | "ENGLISH",
                })
              }
            >
              <option value="">Select writing language...</option>
              <option value="HINDI">Hindi</option>
              <option value="ENGLISH">English</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-pages">Page Count</Label>
            <Input
              id="qr-pages"
              type="number"
              min="1"
              value={form.page_count}
              onChange={(e) => setForm({ ...form, page_count: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-words">Word Count (optional)</Label>
            <Input
              id="qr-words"
              type="number"
              min="1"
              value={form.word_count}
              onChange={(e) => setForm({ ...form, word_count: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-complexity">Complexity</Label>
            <select
              id="qr-complexity"
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={form.complexity_level}
              onChange={(e) =>
                setForm({ ...form, complexity_level: e.target.value as ComplexityLevel })
              }
            >
              <option value="BASIC">Basic</option>
              <option value="INTERMEDIATE">Intermediate</option>
              <option value="ADVANCED">Advanced</option>
              <option value="EXPERT">Expert</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-deadline">Deadline *</Label>
            <Input
              id="qr-deadline"
              type="datetime-local"
              required
              value={form.deadline_at}
              onChange={(e) => setForm({ ...form, deadline_at: e.target.value })}
            />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="qr-inst">Additional Instructions</Label>
            <textarea
              id="qr-inst"
              rows={3}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              value={form.additional_instructions}
              onChange={(e) => setForm({ ...form, additional_instructions: e.target.value })}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <MapPin className="h-4 w-4 text-primary" /> Service Location
              </CardTitle>
              <CardDescription>
                Currently serving Indore, Madhya Pradesh. Enter the actual delivery/coordination
                address and 6-digit PIN code.
              </CardDescription>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={locating}
              onClick={handleUseLocation}
            >
              <Navigation className="mr-1.5 h-3.5 w-3.5" />
              {locating ? "Locating..." : "Optional GPS"}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="qr-address">Full Service Address *</Label>
            <Input
              id="qr-address"
              required
              minLength={5}
              value={form.service_address}
              onChange={(e) => setForm({ ...form, service_address: e.target.value })}
              placeholder="House/Flat no., street, locality"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-city">City *</Label>
            <Input
              id="qr-city"
              required
              value={form.service_city}
              onChange={(e) => setForm({ ...form, service_city: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-state">State *</Label>
            <Input
              id="qr-state"
              required
              value={form.service_state}
              onChange={(e) => setForm({ ...form, service_state: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-pin">PIN Code *</Label>
            <Input
              id="qr-pin"
              required
              pattern="\d{6}"
              maxLength={6}
              value={form.service_pin_code}
              onChange={(e) => setForm({ ...form, service_pin_code: e.target.value })}
              placeholder="6-digit PIN (e.g. 452010)"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="qr-landmark">Landmark (optional)</Label>
            <Input
              id="qr-landmark"
              value={form.service_landmark}
              onChange={(e) => setForm({ ...form, service_landmark: e.target.value })}
              placeholder="Near landmark"
            />
          </div>
        </CardContent>
      </Card>

      {estimate ? (
        <Card className="border-primary/40">
          <CardHeader className="pb-2">
            <CardTitle className="text-base">Server-Calculated Estimate</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 font-mono text-xs">
            {estimate.estimate_available ? (
              <>
                <p>Base: {formatMoney(estimate.base_amount, estimate.currency)}</p>
                <p>Quantity: {formatMoney(estimate.quantity_amount, estimate.currency)}</p>
                <p>Complexity: {formatMoney(estimate.complexity_charge, estimate.currency)}</p>
                <p>
                  Urgency ({estimate.urgency_bucket}):{" "}
                  {formatMoney(estimate.urgency_charge, estimate.currency)}
                </p>
                <p className="border-t border-border pt-2 text-sm font-bold text-primary">
                  Estimated Total Payable:{" "}
                  {formatMoney(estimate.client_total_payable, estimate.currency)}
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">
                This writer uses custom quotations for this service. Submit your request to receive
                a tailored breakdown.
              </p>
            )}
          </CardContent>
        </Card>
      ) : null}

      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="outline" disabled={estimating} onClick={() => void handleEstimate()}>
          {estimating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Calculator className="h-4 w-4" />}
          Preview Estimate
        </Button>
        <Button type="submit" variant="lime" disabled={submitting || !form.vendor_id}>
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          Submit Request
        </Button>
      </div>
    </form>
  );
}

export default function NewClientQuotationPage() {
  return (
    <ProfileShell portal="client" pageTitle="New Quotation Request">
      <React.Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <NewQuotationForm />
      </React.Suspense>
    </ProfileShell>
  );
}
