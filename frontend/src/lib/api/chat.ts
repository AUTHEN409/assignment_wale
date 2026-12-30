import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type ConversationChannel =
  | "CLIENT_VENDOR_ADMIN_GROUP"
  | "ADMIN_CLIENT"
  | "ADMIN_VENDOR";

export type OrderFileCategory =
  | "REFERENCE_MATERIAL"
  | "WORKING_ATTACHMENT"
  | "FINAL_DELIVERY"
  | "REVISION_ATTACHMENT";

export type FileScanStatus = "PENDING_SCAN" | "CLEAN" | "INFECTED" | "SCAN_FAILED";

export interface OrderFileRecord {
  id: string;
  order_id: string;
  conversation_id: string;
  message_id: string | null;
  uploaded_by_user_id: string;
  uploader_role: string;
  category: OrderFileCategory;
  original_filename: string;
  version_number: number;
  mime_type: string;
  size_bytes: number;
  sha256_checksum: string;
  scan_status: FileScanStatus;
  scan_engine: string;
  scan_detail: string | null;
  scanned_at: string | null;
  download_allowed: boolean;
  created_at: string;
}

export interface OrderMessage {
  id: string;
  conversation_id: string;
  order_id: string;
  sender_user_id: string;
  sender_role: string;
  sender_display_name: string | null;
  body: string;
  is_moderated: boolean;
  moderation_reason: string | null;
  moderated_at: string | null;
  attachments: OrderFileRecord[];
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  order_id: string;
  order_number: string;
  conversation_reference_id: string;
  channel: ConversationChannel;
  is_locked: boolean;
  last_message_at: string | null;
  last_message_preview: string | null;
  unread_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessagesResponse {
  conversation: ConversationSummary;
  items: OrderMessage[];
  total: number;
  page: number;
  page_size: number;
}

export interface ConversationFilesResponse {
  items: OrderFileRecord[];
  total: number;
}

export interface ChatAuditEvent {
  id: string;
  order_id: string;
  conversation_id: string | null;
  file_id: string | null;
  actor_user_id: string | null;
  actor_role: string;
  action: string;
  detail: string | null;
  created_at: string;
}

export const CHANNEL_LABELS: Record<ConversationChannel, string> = {
  CLIENT_VENDOR_ADMIN_GROUP: "Group Chat (Client · Writer · Admin)",
  ADMIN_CLIENT: "Private Admin–Client",
  ADMIN_VENDOR: "Private Admin–Writer",
};

export const FILE_CATEGORY_LABELS: Record<OrderFileCategory, string> = {
  REFERENCE_MATERIAL: "Reference Material",
  WORKING_ATTACHMENT: "Working Attachment",
  FINAL_DELIVERY: "Final Delivery",
  REVISION_ATTACHMENT: "Revision Attachment",
};

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function getOrderFileDownloadUrl(fileId: string): string {
  const base = env.apiBaseUrl.replace(/\/+$/, "");
  return `${base}/order-files/${fileId}/download`;
}

const baseOpts = () => ({ baseUrl: env.apiBaseUrl });

export async function listOrderConversations(orderId: string): Promise<ConversationSummary[]> {
  return apiRequest<ConversationSummary[]>(`/orders/${orderId}/conversations`, baseOpts());
}

export async function getConversationMessages(
  conversationId: string,
  page = 1,
  pageSize = 50
): Promise<ConversationMessagesResponse> {
  return apiRequest<ConversationMessagesResponse>(
    `/conversations/${conversationId}/messages?page=${page}&page_size=${pageSize}`,
    baseOpts()
  );
}

export async function sendConversationMessage(
  conversationId: string,
  body: string
): Promise<OrderMessage> {
  return apiRequest<OrderMessage>(`/conversations/${conversationId}/messages`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export async function markConversationRead(
  conversationId: string,
  lastReadMessageId?: string | null
): Promise<ConversationSummary> {
  return apiRequest<ConversationSummary>(`/conversations/${conversationId}/read`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ last_read_message_id: lastReadMessageId ?? null }),
  });
}

export async function uploadConversationFile(
  conversationId: string,
  payload: { file: File; category: OrderFileCategory; messageId?: string }
): Promise<OrderFileRecord> {
  const form = new FormData();
  form.append("file", payload.file);
  form.append("category", payload.category);
  if (payload.messageId) {
    form.append("message_id", payload.messageId);
  }
  return apiRequest<OrderFileRecord>(`/conversations/${conversationId}/files`, {
    ...baseOpts(),
    method: "POST",
    body: form,
    timeoutMs: 30000,
  });
}

export async function listConversationFiles(
  conversationId: string
): Promise<ConversationFilesResponse> {
  return apiRequest<ConversationFilesResponse>(`/conversations/${conversationId}/files`, baseOpts());
}

export async function adminModerateMessage(
  messageId: string,
  reason: string
): Promise<OrderMessage> {
  return apiRequest<OrderMessage>(`/admin/messages/${messageId}/moderate`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function adminLockConversation(
  conversationId: string,
  isLocked: boolean,
  reason: string
): Promise<ConversationSummary> {
  return apiRequest<ConversationSummary>(`/admin/conversations/${conversationId}/lock`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ is_locked: isLocked, reason }),
  });
}

export async function listOrderChatAudit(orderId: string): Promise<ChatAuditEvent[]> {
  return apiRequest<ChatAuditEvent[]>(`/admin/orders/${orderId}/chat-audit`, baseOpts());
}
