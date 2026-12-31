import { apiRequest } from "@/lib/api/client";

export interface AdminAuditEvent {
  id: string;
  actor_user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  outcome: string;
  reason: string | null;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminOverview {
  total_users: number;
  active_users: number;
  suspended_users: number;
  total_clients: number;
  total_vendors: number;
  pending_vendor_verifications: number;
  total_orders: number;
  pending_orders: number;
  active_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  disputed_orders: number;
  pending_payments: number;
  pending_refunds: number;
  open_moderation_reports: number;
  recent_admin_activity: AdminAuditEvent[];
}

export interface AdminUserItem {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
  is_active: boolean;
  is_email_verified: boolean;
  created_at: string;
}

export interface AdminUserListResponse {
  items: AdminUserItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminClientItem {
  user_id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  city: string | null;
  state: string | null;
  completion_percentage: number;
  order_count: number;
  created_at: string;
}

export interface ModerationReport {
  id: string;
  reporter_user_id: string | null;
  entity_type: string;
  entity_id: string;
  reason: string;
  description: string | null;
  status: string;
  action_taken: string | null;
  admin_notes: string | null;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface PlatformAnnouncement {
  id: string;
  title: string;
  body: string;
  target_audience: "ALL" | "CLIENTS" | "VENDORS";
  is_active: boolean;
  created_by_user_id: string | null;
  created_at: string;
}

export interface PlatformSetting {
  key: string;
  value_json: Record<string, unknown>;
  description: string | null;
  updated_by_user_id: string | null;
  updated_at: string;
}

export function fetchAdminOverview() {
  return apiRequest<AdminOverview>("/admin/overview");
}

export function fetchAdminUsers(params: {
  search?: string;
  role?: string;
  page?: number;
  page_size?: number;
}) {
  const qs = new URLSearchParams();
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.role?.trim()) qs.set("role", params.role.trim());
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 20));
  return apiRequest<AdminUserListResponse>(`/admin/users?${qs.toString()}`);
}

export function updateAdminUserStatus(userId: string, isActive: boolean, reason: string) {
  return apiRequest<AdminUserItem>(`/admin/users/${userId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive, reason }),
  });
}

export function fetchAdminClients(search?: string) {
  const qs = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return apiRequest<AdminClientItem[]>(`/admin/clients${qs}`);
}

export function fetchAdminModerationReports(status?: string) {
  const qs = status?.trim() ? `?status=${encodeURIComponent(status.trim())}` : "";
  return apiRequest<ModerationReport[]>(`/admin/moderation/reports${qs}`);
}

export function reviewAdminModerationReport(
  reportId: string,
  payload: { status: "UNDER_REVIEW" | "RESOLVED" | "DISMISSED"; action_taken?: string; admin_notes: string },
) {
  return apiRequest<ModerationReport>(`/admin/moderation/reports/${reportId}/review`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchActiveAnnouncements() {
  return apiRequest<PlatformAnnouncement[]>("/announcements");
}

export function createAdminAnnouncement(payload: {
  title: string;
  body: string;
  target_audience: "ALL" | "CLIENTS" | "VENDORS";
  is_active: boolean;
}) {
  return apiRequest<PlatformAnnouncement>("/admin/announcements", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function toggleAdminAnnouncement(id: string) {
  return apiRequest<PlatformAnnouncement>(`/admin/announcements/${id}/toggle`, {
    method: "PATCH",
  });
}

export function fetchAdminSettings() {
  return apiRequest<PlatformSetting[]>("/admin/settings");
}

export function upsertAdminSetting(
  key: string,
  valueJson: Record<string, unknown>,
  description?: string,
) {
  return apiRequest<PlatformSetting>(`/admin/settings/${encodeURIComponent(key)}`, {
    method: "PUT",
    body: JSON.stringify({ value_json: valueJson, description: description ?? null }),
  });
}

export function fetchAdminAuditLogs(params?: { action?: string; entity_type?: string; limit?: number }) {
  const qs = new URLSearchParams();
  if (params?.action?.trim()) qs.set("action", params.action.trim());
  if (params?.entity_type?.trim()) qs.set("entity_type", params.entity_type.trim());
  qs.set("limit", String(params?.limit ?? 100));
  return apiRequest<AdminAuditEvent[]>(`/admin/audit-logs?${qs.toString()}`);
}
