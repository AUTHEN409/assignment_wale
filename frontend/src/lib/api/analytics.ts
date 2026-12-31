import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export interface OrderCounts {
  total: number;
  pending: number;
  active: number;
  completed: number;
  cancelled: number;
  disputed: number;
}

export interface LanguageCountItem {
  language: string;
  count: number;
}

export interface CategoryCountItem {
  category: string;
  count: number;
}

export interface MonthlyAmountItem {
  month: string;
  count: number;
  amount: string;
}

export interface AdminOverviewAnalytics {
  total_users: number;
  active_users: number;
  inactive_users: number;
  total_clients: number;
  total_vendors: number;
  verified_vendors: number;
  unverified_vendors: number;
  orders: OrderCounts;
  monthly_registrations: { month: string; count: number }[];
}

export interface AdminFinanceAnalytics {
  currency: string;
  gross_transaction_value: string;
  platform_commission_earned: string;
  vendor_gross_earnings: string;
  vendor_net_payable: string;
  payouts_completed: string;
  pending_payouts: string;
  refunds_paid: string;
  payment_status_counts: Record<string, number>;
  monthly_trends: MonthlyAmountItem[];
}

export interface AdminOrdersAnalytics {
  counts: OrderCounts;
  by_category: CategoryCountItem[];
  by_language: LanguageCountItem[];
  monthly_trends: MonthlyAmountItem[];
}

export interface AdminLanguagesAnalytics {
  assignments_by_language: LanguageCountItem[];
  completed_by_language: LanguageCountItem[];
}

export interface ClientAnalytics {
  currency: string;
  orders: OrderCounts;
  total_spending: string;
  average_order_value: string;
  pending_payments: number;
  refunds_paid: string;
  by_category: CategoryCountItem[];
  by_language: LanguageCountItem[];
  monthly_spending: MonthlyAmountItem[];
}

export interface VendorAnalytics {
  currency: string;
  orders: OrderCounts;
  gross_order_value: string;
  platform_commission_deducted: string;
  net_earnings: string;
  payouts_completed: string;
  completion_rate_pct: number;
  by_category: CategoryCountItem[];
  by_language_completed: LanguageCountItem[];
  monthly_earnings: MonthlyAmountItem[];
}

function dateQs(startDate?: string, endDate?: string): string {
  const qs = new URLSearchParams();
  if (startDate?.trim()) qs.set("start_date", startDate.trim());
  if (endDate?.trim()) qs.set("end_date", endDate.trim());
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export function fetchAdminOverviewAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<AdminOverviewAnalytics>(`/analytics/admin/overview${dateQs(startDate, endDate)}`);
}

export function fetchAdminFinanceAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<AdminFinanceAnalytics>(`/analytics/admin/finance${dateQs(startDate, endDate)}`);
}

export function fetchAdminOrdersAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<AdminOrdersAnalytics>(`/analytics/admin/orders${dateQs(startDate, endDate)}`);
}

export function fetchAdminLanguagesAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<AdminLanguagesAnalytics>(
    `/analytics/admin/languages${dateQs(startDate, endDate)}`,
  );
}

export function fetchClientAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<ClientAnalytics>(`/analytics/client/overview${dateQs(startDate, endDate)}`);
}

export function fetchVendorAnalytics(startDate?: string, endDate?: string) {
  return apiRequest<VendorAnalytics>(`/analytics/vendor/overview${dateQs(startDate, endDate)}`);
}

export function buildReportExportUrl(
  reportType: "orders" | "finance" | "languages",
  format: "csv" | "xlsx" | "pdf",
  startDate?: string,
  endDate?: string,
): string {
  const qs = new URLSearchParams({ report_type: reportType, format });
  if (startDate?.trim()) qs.set("start_date", startDate.trim());
  if (endDate?.trim()) qs.set("end_date", endDate.trim());
  return `${env.apiBaseUrl}/analytics/reports/export?${qs.toString()}`;
}
