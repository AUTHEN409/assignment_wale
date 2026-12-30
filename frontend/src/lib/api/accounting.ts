import { apiRequest } from "@/lib/api/client";

export type PayoutMethod = "UPI" | "BANK_TRANSFER";

export interface LedgerLine {
  id: string;
  account_id: string;
  account_code: string | null;
  direction: "DEBIT" | "CREDIT";
  amount: string;
  currency: string;
}

export interface JournalEntry {
  id: string;
  entry_type: string;
  idempotency_key: string;
  order_id: string | null;
  payment_id: string | null;
  payout_id: string | null;
  refund_id: string | null;
  description: string;
  created_at: string;
  lines: LedgerLine[];
}

export interface VendorPayoutAccount {
  id: string;
  vendor_profile_id: string;
  preferred_method: PayoutMethod;
  upi_id: string | null;
  account_holder_name: string | null;
  bank_name: string | null;
  account_number: string | null;
  ifsc_code: string | null;
  updated_at: string;
}

export interface VendorPayout {
  id: string;
  vendor_profile_id: string;
  vendor_display_name: string | null;
  order_id: string | null;
  amount: string;
  currency: string;
  payment_method: PayoutMethod;
  transaction_reference: string | null;
  payment_date: string | null;
  status: string;
  processed_by_user_id: string | null;
  notes: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface RecoveryHistoryItem {
  journal_entry_id: string;
  entry_type: string;
  order_id: string | null;
  refund_id: string | null;
  amount: string;
  currency: string;
  description: string;
  created_at: string;
}

export interface WriterReceivableSummaryItem {
  vendor_profile_id: string;
  vendor_display_name: string | null;
  recoverable_balance: string;
  currency: string;
}

export interface WriterEarningsSummary {
  currency: string;
  total_earnings: string;
  pending_earnings: string;
  available_payout_balance: string;
  outstanding_recoverable_balance: string;
  recovered_from_future_earnings: string;
  paid_earnings: string;
  payout_account: VendorPayoutAccount | null;
  payouts: VendorPayout[];
  recovery_history: RecoveryHistoryItem[];
}

export interface ManualRefund {
  id: string;
  order_id: string;
  payment_id: string;
  amount: string;
  currency: string;
  payment_method: PayoutMethod;
  reason: string;
  status: "REQUESTED" | "APPROVED" | "PAID" | "REJECTED";
  transaction_reference: string | null;
  destination_type: "ORIGINAL_SOURCE" | "UPI" | "BANK_TRANSFER" | null;
  destination_upi_masked: string | null;
  destination_account_holder: string | null;
  destination_bank_name: string | null;
  destination_account_number_masked: string | null;
  destination_ifsc_masked: string | null;
  destination_ownership_confirmed: boolean;
  destination_verified: boolean;
  destination_verified_by_user_id: string | null;
  destination_verified_at: string | null;
  destination_verification_note: string | null;
  reviewed_by_user_id: string | null;
  review_reason: string | null;
  reviewed_at: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface AdminFinanceSummary {
  currency: string;
  total_verified_revenue: string;
  platform_commission_revenue: string;
  client_funds_held: string;
  writer_payable_balance: string;
  writer_receivable_balance: string;
  total_writer_payouts: string;
  total_refunds_paid: string;
  pending_refund_requests: number;
  writer_receivables: WriterReceivableSummaryItem[];
  recovery_history: RecoveryHistoryItem[];
  ledger_balanced: boolean;
}

export interface FinancialAuditEvent {
  id: string;
  actor_user_id: string | null;
  actor_role: string;
  action: string;
  order_id: string | null;
  payout_id: string | null;
  refund_id: string | null;
  detail: string | null;
  created_at: string;
}

export function fetchVendorEarnings() {
  return apiRequest<WriterEarningsSummary>("/vendor/earnings");
}

export function updateVendorPayoutAccount(payload: {
  preferred_method: PayoutMethod;
  upi_id?: string | null;
  account_holder_name?: string | null;
  bank_name?: string | null;
  account_number?: string | null;
  ifsc_code?: string | null;
}) {
  return apiRequest<VendorPayoutAccount>("/vendor/payout-account", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function fetchAdminFinanceSummary() {
  return apiRequest<AdminFinanceSummary>("/admin/finance/summary");
}

export function fetchAdminLedger(limit = 50, offset = 0) {
  return apiRequest<JournalEntry[]>(`/admin/finance/ledger?limit=${limit}&offset=${offset}`);
}

export function fetchAdminPayouts() {
  return apiRequest<VendorPayout[]>("/admin/finance/payouts");
}

export function recordAdminPayout(payload: {
  vendor_profile_id: string;
  order_id?: string | null;
  amount: string;
  payment_method: PayoutMethod;
  transaction_reference: string;
  notes?: string | null;
}) {
  return apiRequest<VendorPayout>("/admin/finance/payouts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchAdminRefunds() {
  return apiRequest<ManualRefund[]>("/admin/finance/refunds");
}

export function verifyAdminRefundDestination(refundId: string, verificationNote: string) {
  return apiRequest<ManualRefund>(`/admin/finance/refunds/${refundId}/verify-destination`, {
    method: "POST",
    body: JSON.stringify({ verification_note: verificationNote }),
  });
}

export function approveAdminRefund(refundId: string, reviewReason: string) {
  return apiRequest<ManualRefund>(`/admin/finance/refunds/${refundId}/approve`, {
    method: "POST",
    body: JSON.stringify({ review_reason: reviewReason }),
  });
}

export function rejectAdminRefund(refundId: string, reviewReason: string) {
  return apiRequest<ManualRefund>(`/admin/finance/refunds/${refundId}/reject`, {
    method: "POST",
    body: JSON.stringify({ review_reason: reviewReason }),
  });
}

export function markAdminRefundPaid(
  refundId: string,
  payload: { transaction_reference: string; review_reason?: string | null },
) {
  return apiRequest<ManualRefund>(`/admin/finance/refunds/${refundId}/mark-paid`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface AdminWriterBalanceItem {
  vendor_profile_id: string;
  display_name: string;
  currency: string;
  available_payable_balance: string;
  outstanding_recoverable_balance: string;
}

export function fetchAdminWriterBalances(search?: string) {
  const qs = search && search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return apiRequest<AdminWriterBalanceItem[]>(`/admin/finance/writer-balances${qs}`);
}

export function requestClientRefund(
  orderId: string,
  payload: {
    order_id: string;
    payment_id: string;
    amount: string;
    payment_method: PayoutMethod;
    reason: string;
    destination_type: "ORIGINAL_SOURCE" | "UPI" | "BANK_TRANSFER";
    destination_upi_id?: string | null;
    destination_account_holder?: string | null;
    destination_bank_name?: string | null;
    destination_account_number?: string | null;
    destination_ifsc_code?: string | null;
    destination_ownership_confirmed: boolean;
  },
) {
  return apiRequest<ManualRefund>(`/client/orders/${orderId}/refunds`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchClientOrderRefunds(orderId: string) {
  return apiRequest<ManualRefund[]>(`/client/orders/${orderId}/refunds`);
}

export function fetchAdminFinancialAuditEvents(limit = 100) {
  return apiRequest<FinancialAuditEvent[]>(`/admin/finance/audit-events?limit=${limit}`);
}
