import { apiRequest } from "@/lib/api/client";

export interface NotificationItem {
  id: string;
  user_id: string;
  type: string;
  title: string;
  body: string;
  link_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
  total: number;
  page: number;
  page_size: number;
}

export interface UnreadCountResponse {
  unread_count: number;
}

export interface MarkAllReadResponse {
  marked_count: number;
  unread_count: number;
}

export function fetchNotifications(page = 1, pageSize = 15, unreadOnly = false) {
  return apiRequest<NotificationListResponse>(
    `/notifications?page=${page}&page_size=${pageSize}&unread_only=${unreadOnly}`,
  );
}

export function fetchUnreadNotificationCount() {
  return apiRequest<UnreadCountResponse>("/notifications/unread-count");
}

export function markNotificationRead(id: string) {
  return apiRequest<NotificationItem>(`/notifications/${id}/read`, {
    method: "POST",
  });
}

export function markAllNotificationsRead() {
  return apiRequest<MarkAllReadResponse>("/notifications/read-all", {
    method: "POST",
  });
}
