import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type PricingModel = "FIXED" | "PER_PAGE" | "PER_WORD" | "PER_HOUR" | "CUSTOM_QUOTE";
export type WorkMode = "DIGITAL" | "HANDWRITTEN" | "BOTH";
export type RequestWorkMode = "DIGITAL" | "HANDWRITTEN";
export type ComplexityLevel = "BASIC" | "INTERMEDIATE" | "ADVANCED" | "EXPERT";
export type PolicyScope = "WRITER_QUOTATION" | "NOTES_MARKETPLACE";

export interface ServiceCategory {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  default_pricing_model: PricingModel;
  allowed_pricing_models: PricingModel[];
  pricing_unit: string;
  is_active: boolean;
}

export interface VendorServicePricing {
  id: string;
  vendor_profile_id: string;
  service_category_id: string;
  service_name: string | null;
  service_slug: string | null;
  pricing_unit: string | null;
  subject: string | null;
  work_mode: WorkMode;
  pricing_model: PricingModel;
  currency: string;
  base_price: string;
  rate_per_unit: string;
  minimum_order_amount: string;
  complexity_surcharges: Record<string, string>;
  urgency_surcharges: Record<string, string>;
  custom_pricing_notes: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PriceEstimate {
  estimate_available: boolean;
  pricing_model: PricingModel;
  currency: string;
  urgency_bucket: string;
  base_amount: string;
  quantity_amount: string;
  complexity_charge: string;
  urgency_charge: string;
  additional_charge: string;
  discount_amount: string;
  subtotal_amount: string;
  platform_commission_rate_pct: string;
  platform_commission_amount: string;
  writer_expected_earnings: string;
  client_total_payable: string;
}

export interface Quotation {
  id: string;
  quotation_request_id: string;
  vendor_profile_id: string;
  version_number: number;
  pricing_model: PricingModel;
  currency: string;
  base_amount: string;
  quantity_amount: string;
  complexity_charge: string;
  urgency_charge: string;
  additional_charge: string;
  discount_amount: string;
  subtotal_amount: string;
  platform_commission_rate_pct: string;
  platform_commission_amount: string;
  writer_expected_earnings: string;
  client_total_payable: string;
  breakdown_notes: string | null;
  valid_until: string;
  status: string;
  accepted_at: string | null;
  rejected_at: string | null;
  created_at: string;
}

export interface QuotationStatusHistory {
  id: string;
  quotation_id: string | null;
  actor_user_id: string | null;
  previous_status: string;
  new_status: string;
  reason: string | null;
  created_at: string;
}

export interface QuotationRequestCreatePayload {
  vendor_id: string;
  service_category_id: string;
  title: string;
  subject?: string | null;
  work_mode: RequestWorkMode;
  page_count?: number | null;
  word_count?: number | null;
  estimated_hours?: string | null;
  complexity_level: ComplexityLevel;
  deadline_at: string;
  additional_instructions?: string | null;
  writing_language: "HINDI" | "ENGLISH";
  idempotency_key?: string | null;
  service_address: string;
  service_city: string;
  service_state: string;
  service_pin_code: string;
  service_landmark?: string | null;
  service_latitude?: number | null;
  service_longitude?: number | null;
}

export interface QuotationRequest {
  id: string;
  client_user_id: string;
  vendor_profile_id: string;
  vendor_display_name: string | null;
  service_category_id: string;
  service_name: string | null;
  title: string;
  subject: string | null;
  work_mode: RequestWorkMode;
  page_count: number | null;
  word_count: number | null;
  estimated_hours: string | null;
  complexity_level: ComplexityLevel;
  deadline_at: string;
  additional_instructions: string | null;
  writing_language?: string | null;
  service_address?: string | null;
  service_area_id?: string | null;
  service_city?: string | null;
  service_state?: string | null;
  service_pin_code?: string | null;
  service_landmark?: string | null;
  service_latitude?: string | null;
  service_longitude?: string | null;
  estimated_snapshot: Record<string, string | boolean> | null;
  status: string;
  accepted_quote_id: string | null;
  quotations: Quotation[];
  status_history: QuotationStatusHistory[];
  created_at: string;
  updated_at: string;
}

export interface PlatformPolicy {
  id: string;
  policy_scope: PolicyScope;
  currency: string;
  min_price: string;
  max_price: string;
  commission_rate_pct: string;
  max_urgency_surcharge_pct: string;
  max_complexity_surcharge_pct: string;
  max_discount_pct: string;
  enabled_pricing_models: PricingModel[];
  default_quote_validity_hours: number;
  is_active: boolean;
  updated_at: string;
}

export interface PricingAuditLog {
  id: string;
  actor_user_id: string | null;
  entity_type: string;
  entity_id: string;
  action: string;
  reason: string | null;
  created_at: string;
}

export interface AdminQuotationStats {
  total_requests: number;
  requested_count: number;
  quoted_count: number;
  accepted_count: number;
  rejected_count: number;
  expired_count: number;
  total_accepted_value: string;
  total_expected_commission: string;
  currency: string;
}

export interface PaginatedAdminQuotations {
  items: QuotationRequest[];
  total: number;
  page: number;
  page_size: number;
  stats: AdminQuotationStats;
}

export const PRICING_MODEL_LABELS: Record<PricingModel, string> = {
  FIXED: "Fixed price",
  PER_PAGE: "Per page",
  PER_WORD: "Per word",
  PER_HOUR: "Per hour",
  CUSTOM_QUOTE: "Custom quotation",
};

export function formatMoney(amount: string | number | null | undefined, currency = "INR"): string {
  if (amount === null || amount === undefined || amount === "") return "—";
  const num = typeof amount === "number" ? amount : Number(amount);
  if (!Number.isFinite(num)) return "—";
  return `${currency} ${num.toFixed(2)}`;
}

export const pricingApi = {
  listServices: () =>
    apiRequest<ServiceCategory[]>("/pricing/services", { baseUrl: env.apiBaseUrl }),
  listVendorPublicPricing: (vendorId: string) =>
    apiRequest<VendorServicePricing[]>(`/pricing/vendors/${vendorId}`, {
      baseUrl: env.apiBaseUrl,
    }),
  estimate: (payload: {
    vendor_id: string;
    service_category_id: string;
    work_mode: RequestWorkMode;
    page_count?: number | null;
    word_count?: number | null;
    estimated_hours?: string | null;
    complexity_level: ComplexityLevel;
    deadline_at: string;
  }) =>
    apiRequest<PriceEstimate>("/pricing/estimate", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  myPricing: () =>
    apiRequest<VendorServicePricing[]>("/vendor/pricing", { baseUrl: env.apiBaseUrl }),
  createPricing: (payload: Record<string, unknown>) =>
    apiRequest<VendorServicePricing>("/vendor/pricing", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePricing: (id: string, payload: Record<string, unknown>) =>
    apiRequest<VendorServicePricing>(`/vendor/pricing/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deletePricing: (id: string) =>
    apiRequest<void>(`/vendor/pricing/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
  // Client quotations
  createQuotationRequest: (payload: QuotationRequestCreatePayload) =>
    apiRequest<QuotationRequest>("/client/quotations", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listClientQuotations: () =>
    apiRequest<QuotationRequest[]>("/client/quotations", { baseUrl: env.apiBaseUrl }),
  getClientQuotation: (id: string) =>
    apiRequest<QuotationRequest>(`/client/quotations/${id}`, { baseUrl: env.apiBaseUrl }),
  acceptQuote: (requestId: string, quoteId: string) =>
    apiRequest<QuotationRequest>(`/client/quotations/${requestId}/quotes/${quoteId}/accept`, {
      baseUrl: env.apiBaseUrl,
      method: "POST",
    }),
  rejectQuote: (requestId: string, quoteId: string, reason?: string) =>
    apiRequest<QuotationRequest>(`/client/quotations/${requestId}/quotes/${quoteId}/reject`, {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ reason: reason || null }),
    }),
  cancelRequest: (requestId: string, reason?: string) =>
    apiRequest<QuotationRequest>(`/client/quotations/${requestId}/cancel`, {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ reason: reason || null }),
    }),
  // Vendor quotations
  listVendorQuotations: () =>
    apiRequest<QuotationRequest[]>("/vendor/quotations", { baseUrl: env.apiBaseUrl }),
  submitQuote: (requestId: string, payload: Record<string, unknown>) =>
    apiRequest<QuotationRequest>(`/vendor/quotations/${requestId}/quote`, {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  vendorRejectRequest: (requestId: string, reason?: string) =>
    apiRequest<QuotationRequest>(`/vendor/quotations/${requestId}/reject`, {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ reason: reason || null }),
    }),
  // Admin pricing
  getPolicy: (scope: PolicyScope) =>
    apiRequest<PlatformPolicy>(`/admin/pricing/policies/${scope}`, { baseUrl: env.apiBaseUrl }),
  updatePolicy: (scope: PolicyScope, payload: Record<string, unknown>) =>
    apiRequest<PlatformPolicy>(`/admin/pricing/policies/${scope}`, {
      baseUrl: env.apiBaseUrl,
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  adminListServices: () =>
    apiRequest<ServiceCategory[]>("/admin/pricing/services", { baseUrl: env.apiBaseUrl }),
  adminListQuotations: () =>
    apiRequest<PaginatedAdminQuotations>("/admin/quotations", { baseUrl: env.apiBaseUrl }),
  adminAuditLogs: () =>
    apiRequest<PricingAuditLog[]>("/admin/pricing/audit-logs", { baseUrl: env.apiBaseUrl }),
};
