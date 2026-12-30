import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type ManualPaymentMethod = "UPI" | "BANK_TRANSFER" | "CASH";
export type ManualPaymentStatus =
  | "PENDING"
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "SUCCEEDED"
  | "REJECTED"
  | "FAILED"
  | "CANCELLED";

export interface PublicPaymentInstructions {
  is_enabled: boolean;
  is_configured: boolean;
  upi_id: string | null;
  upi_display_name: string | null;
  bank_account_holder: string | null;
  bank_name: string | null;
  bank_account_number: string | null;
  bank_ifsc: string | null;
  upi_qr_url: string | null;
  accepted_methods: ManualPaymentMethod[];
  instructions: string | null;
}

export interface AdminPaymentSettings extends PublicPaymentInstructions {
  updated_at: string | null;
}

export interface PaymentStatusHistoryItem {
  id: string;
  actor_user_id: string | null;
  actor_role: string;
  previous_status: string;
  new_status: string;
  reason: string | null;
  created_at: string;
}

export interface ManualPaymentRecord {
  id: string;
  order_id: string;
  client_user_id: string;
  order_number: string | null;
  payment_method: ManualPaymentMethod;
  amount: string;
  currency: string;
  transaction_reference: string | null;
  payment_date: string | null;
  client_notes: string | null;
  has_proof: boolean;
  proof_filename: string | null;
  proof_mime_type: string | null;
  proof_size_bytes: number | null;
  status: ManualPaymentStatus;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  rejection_reason: string | null;
  submitted_at: string;
  created_at: string;
  updated_at: string;
  status_history: PaymentStatusHistoryItem[];
}

export interface ManualPaymentListResponse {
  items: ManualPaymentRecord[];
  total: number;
  page: number;
  page_size: number;
}

export const PAYMENT_STATUS_LABELS: Record<ManualPaymentStatus, string> = {
  PENDING: "Awaiting Client Payment",
  SUBMITTED: "Payment Submitted",
  UNDER_REVIEW: "Under Admin Verification",
  SUCCEEDED: "Payment Verified",
  REJECTED: "Payment Rejected",
  FAILED: "Failed",
  CANCELLED: "Cancelled",
};

const baseOpts = () => ({ baseUrl: env.apiBaseUrl });

export function getPaymentProofDownloadUrl(paymentId: string): string {
  return `${env.apiBaseUrl.replace(/\/+$/, "")}/payments/${paymentId}/proof`;
}

export async function getClientPaymentInstructions(): Promise<PublicPaymentInstructions> {
  return apiRequest<PublicPaymentInstructions>("/client/payment-instructions", baseOpts());
}

export async function submitManualPayment(
  orderId: string,
  payload: {
    payment_method: ManualPaymentMethod;
    transaction_reference?: string;
    payment_date?: string;
    client_notes?: string;
    proof?: File | null;
  }
): Promise<ManualPaymentRecord> {
  const form = new FormData();
  form.append("payment_method", payload.payment_method);
  if (payload.transaction_reference?.trim()) {
    form.append("transaction_reference", payload.transaction_reference.trim());
  }
  if (payload.payment_date?.trim()) {
    form.append("payment_date", payload.payment_date.trim());
  }
  if (payload.client_notes?.trim()) {
    form.append("client_notes", payload.client_notes.trim());
  }
  if (payload.proof) {
    form.append("proof", payload.proof);
  }
  return apiRequest<ManualPaymentRecord>(`/client/orders/${orderId}/payments`, {
    ...baseOpts(),
    method: "POST",
    body: form,
    timeoutMs: 30000,
  });
}

export async function listClientOrderPayments(orderId: string): Promise<ManualPaymentRecord[]> {
  return apiRequest<ManualPaymentRecord[]>(`/client/orders/${orderId}/payments`, baseOpts());
}

export async function listClientPayments(
  params: { status?: string; page?: number; page_size?: number } = {}
): Promise<ManualPaymentListResponse> {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<ManualPaymentListResponse>(`/client/payments${suffix}`, baseOpts());
}

export async function adminGetPaymentSettings(): Promise<AdminPaymentSettings> {
  return apiRequest<AdminPaymentSettings>("/admin/payment-settings", baseOpts());
}

export async function adminUpdatePaymentSettings(
  payload: Omit<AdminPaymentSettings, "is_configured" | "updated_at">
): Promise<AdminPaymentSettings> {
  return apiRequest<AdminPaymentSettings>("/admin/payment-settings", {
    ...baseOpts(),
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function adminListPayments(
  params: { status?: string; search?: string; page?: number; page_size?: number } = {}
): Promise<ManualPaymentListResponse> {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<ManualPaymentListResponse>(`/admin/payments${suffix}`, baseOpts());
}

export async function adminMarkPaymentUnderReview(
  paymentId: string
): Promise<ManualPaymentRecord> {
  return apiRequest<ManualPaymentRecord>(`/admin/payments/${paymentId}/mark-under-review`, {
    ...baseOpts(),
    method: "POST",
  });
}

export async function adminApprovePayment(
  paymentId: string,
  notes?: string
): Promise<ManualPaymentRecord> {
  return apiRequest<ManualPaymentRecord>(`/admin/payments/${paymentId}/approve`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ notes: notes || undefined }),
  });
}

export async function adminRejectPayment(
  paymentId: string,
  reason: string
): Promise<ManualPaymentRecord> {
  return apiRequest<ManualPaymentRecord>(`/admin/payments/${paymentId}/reject`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}
