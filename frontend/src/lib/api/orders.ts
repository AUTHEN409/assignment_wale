import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type OrderStatus =
  | "CONFIRMED"
  | "AWAITING_MATERIAL"
  | "MATERIAL_PICKUP_SCHEDULED"
  | "MATERIAL_IN_TRANSIT"
  | "MATERIAL_RECEIVED"
  | "IN_PROGRESS"
  | "SUBMITTED"
  | "REVISION_REQUESTED"
  | "COMPLETED"
  | "CANCEL_REQUESTED"
  | "CANCELLED"
  | "DISPUTED";

export type LogisticsStatus =
  | "NOT_REQUIRED"
  | "REQUESTED"
  | "SCHEDULED"
  | "PICKED_UP"
  | "IN_TRANSIT"
  | "RECEIVED_BY_WRITER"
  | "RETURN_REQUESTED"
  | "RETURN_SCHEDULED"
  | "RETURN_IN_TRANSIT"
  | "DELIVERED"
  | "FAILED"
  | "CANCELLED";

export type DisputeStatus = "OPEN" | "UNDER_REVIEW" | "RESOLVED" | "CLOSED";

export interface OrderStatusHistoryItem {
  id: string;
  actor_user_id: string | null;
  actor_role: string;
  previous_status: string;
  new_status: string;
  reason: string | null;
  created_at: string;
}

export interface OrderMilestone {
  id: string;
  title: string;
  description: string | null;
  sort_order: number;
  is_completed: boolean;
  completed_at: string | null;
  created_at: string;
}

export interface OrderDeadlineChange {
  id: string;
  requested_by_user_id: string | null;
  previous_deadline_at: string;
  requested_deadline_at: string;
  reason: string;
  status: string;
  reviewed_by_user_id: string | null;
  review_reason: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface OrderCancellationRequest {
  id: string;
  requested_by_user_id: string | null;
  actor_role: string;
  reason: string;
  status: string;
  reviewed_by_user_id: string | null;
  review_reason: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface OrderDisputePublic {
  id: string;
  opened_by_user_id: string | null;
  opened_by_role: string;
  reason: string;
  description: string;
  status: DisputeStatus;
  resolution_summary: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface OrderDisputeAdmin extends OrderDisputePublic {
  admin_notes: string | null;
  resolved_by_user_id: string | null;
}

export interface OrderLogisticsHistoryItem {
  id: string;
  actor_user_id: string | null;
  previous_status: string;
  new_status: string;
  notes: string | null;
  proof_ref: string | null;
  created_at: string;
}

export interface OrderLogistics {
  id: string;
  status: LogisticsStatus;
  pickup_address: string | null;
  pickup_contact_name: string | null;
  pickup_contact_phone: string | null;
  preferred_pickup_window: string | null;
  material_description: string | null;
  special_instructions: string | null;
  assigned_handler_name: string | null;
  assigned_handler_contact?: string | null;
  pickup_proof_ref: string | null;
  delivery_proof_ref: string | null;
  picked_up_at: string | null;
  received_by_writer_at: string | null;
  delivered_at: string | null;
  updated_at: string;
  history: OrderLogisticsHistoryItem[];
}

export interface OrderInternalNote {
  id: string;
  order_id: string;
  author_user_id: string | null;
  note: string;
  created_at: string;
}

export interface OrderSummary {
  id: string;
  order_number: string;
  quotation_request_id: string;
  accepted_quotation_id: string;
  client_user_id: string;
  vendor_profile_id: string;
  service_category_id: string;
  service_name: string | null;
  client_display_name: string | null;
  vendor_display_name: string | null;
  title: string;
  subject: string | null;
  work_mode: string;
  currency: string;
  agreed_amount: string;
  platform_commission_amount?: string;
  writer_expected_earnings?: string;
  status: OrderStatus;
  payment_status?: string;
  service_city?: string | null;
  service_pin_code?: string | null;
  progress_percentage: number;
  agreed_deadline_at: string;
  is_overdue: boolean;
  logistics_status: LogisticsStatus | null;
  conversation_reference_id: string;
  created_at: string;
  updated_at: string;
}

export interface OrderDetail extends OrderSummary {
  requirements_snapshot: Record<string, unknown>;
  pricing_snapshot: Record<string, unknown>;
  started_at: string | null;
  submitted_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  conversation_channels: string[];
  status_history: OrderStatusHistoryItem[];
  milestones: OrderMilestone[];
  deadline_changes: OrderDeadlineChange[];
  cancellation_requests: OrderCancellationRequest[];
  disputes: OrderDisputePublic[];
  logistics: OrderLogistics | null;
}

export interface AdminOrderDetail extends Omit<OrderDetail, "disputes"> {
  platform_commission_amount: string;
  writer_expected_earnings: string;
  disputes: OrderDisputeAdmin[];
  internal_notes: OrderInternalNote[];
}

export interface AdminOrderStats {
  total_orders: number;
  active_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  disputed_orders: number;
  overdue_orders: number;
  pending_cancellations: number;
  awaiting_material: number;
}

export interface OrderListResponse<T = OrderSummary> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminOrderListResponse extends OrderListResponse<OrderSummary> {
  stats: AdminOrderStats;
}

export function buildOrderQuery(params: {
  status?: string;
  search?: string;
  overdue?: boolean;
  page?: number;
  page_size?: number;
}): string {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.search && params.search.trim()) qs.set("search", params.search.trim());
  if (params.overdue === true) qs.set("overdue", "true");
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

const baseOpts = () => ({ baseUrl: env.apiBaseUrl });

export async function listClientOrders(
  params: {
    status?: string;
    search?: string;
    page?: number;
    page_size?: number;
  } = {}
): Promise<OrderListResponse> {
  return apiRequest<OrderListResponse>(`/client/orders${buildOrderQuery(params)}`, baseOpts());
}

export async function getClientOrder(orderId: string): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}`, baseOpts());
}

export async function clientConfirmOrderCompletion(
  orderId: string,
  reason?: string
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}/confirm-completion`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason: reason || undefined }),
  });
}

export async function clientRequestRevision(orderId: string, reason: string): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}/request-revision`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function clientRequestCancellation(
  orderId: string,
  reason: string
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}/cancel-request`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function clientOpenDispute(
  orderId: string,
  payload: { reason: string; description: string }
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}/disputes`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function clientReviewDeadlineChange(
  orderId: string,
  changeId: string,
  payload: { decision: "APPROVED" | "REJECTED"; review_reason?: string }
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(
    `/client/orders/${orderId}/deadline-requests/${changeId}/review`,
    {
      ...baseOpts(),
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function clientUpdateLogistics(
  orderId: string,
  payload: {
    request_pickup: boolean;
    pickup_address: string;
    pickup_contact_name: string;
    pickup_contact_phone: string;
    preferred_pickup_window?: string;
    material_description: string;
    special_instructions?: string;
  }
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/client/orders/${orderId}/logistics`, {
    ...baseOpts(),
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export interface WriterCapacity {
  vendor_profile_id: string;
  active_order_count: number;
  max_capacity: number;
  available_slots: number;
  overdue_order_count: number;
  is_writer_available: boolean;
  availability_label: "AVAILABLE" | "LIMITED_AVAILABILITY" | "CURRENTLY_UNAVAILABLE";
  can_accept_order: boolean;
  rejection_reason_code: string | null;
  rejection_reason: string | null;
  upcoming_deadlines: string[];
}

export async function getVendorCapacity(): Promise<WriterCapacity> {
  return apiRequest<WriterCapacity>("/vendor/orders/capacity", baseOpts());
}

export async function listVendorOrders(
  params: {
    status?: string;
    search?: string;
    page?: number;
    page_size?: number;
  } = {}
): Promise<OrderListResponse> {
  return apiRequest<OrderListResponse>(`/vendor/orders${buildOrderQuery(params)}`, baseOpts());
}

export async function getVendorOrder(orderId: string): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}`, baseOpts());
}

export async function vendorStartOrder(orderId: string, reason?: string): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/start`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason: reason || undefined }),
  });
}

export async function vendorUpdateProgress(
  orderId: string,
  progress_percentage: number
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/progress`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ progress_percentage }),
  });
}

export async function vendorAddMilestone(
  orderId: string,
  payload: { title: string; description?: string; sort_order?: number }
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/milestones`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function vendorToggleMilestone(
  orderId: string,
  milestoneId: string,
  is_completed: boolean
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/milestones/${milestoneId}`, {
    ...baseOpts(),
    method: "PATCH",
    body: JSON.stringify({ is_completed }),
  });
}

export async function vendorSubmitOrder(orderId: string, reason?: string): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/submit`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason: reason || undefined }),
  });
}

export async function vendorRespondRevision(
  orderId: string,
  reason?: string
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/respond-revision`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason: reason || undefined }),
  });
}

export async function vendorRequestDeadlineChange(
  orderId: string,
  payload: { requested_deadline_at: string; reason: string }
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/deadline-requests`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function vendorRequestCancellation(
  orderId: string,
  reason: string
): Promise<OrderDetail> {
  return apiRequest<OrderDetail>(`/vendor/orders/${orderId}/cancel-request`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function listAdminOrders(
  params: {
    status?: string;
    search?: string;
    overdue?: boolean;
    page?: number;
    page_size?: number;
  } = {}
): Promise<AdminOrderListResponse> {
  return apiRequest<AdminOrderListResponse>(`/admin/orders${buildOrderQuery(params)}`, baseOpts());
}

export async function getAdminOrder(orderId: string): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(`/admin/orders/${orderId}`, baseOpts());
}

export async function adminChangeOrderStatus(
  orderId: string,
  payload: { new_status: OrderStatus; reason: string }
): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(`/admin/orders/${orderId}/status`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function adminAddInternalNote(
  orderId: string,
  note: string
): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(`/admin/orders/${orderId}/internal-notes`, {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify({ note }),
  });
}

export async function adminReviewCancellation(
  orderId: string,
  requestId: string,
  payload: { decision: "APPROVED" | "REJECTED"; review_reason: string }
): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(
    `/admin/orders/${orderId}/cancellations/${requestId}/review`,
    {
      ...baseOpts(),
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function adminResolveDispute(
  orderId: string,
  disputeId: string,
  payload: {
    status: DisputeStatus;
    resolution_summary: string;
    admin_notes?: string;
    restore_order_status?: OrderStatus;
  }
): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(
    `/admin/orders/${orderId}/disputes/${disputeId}/resolve`,
    {
      ...baseOpts(),
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function adminUpdateLogistics(
  orderId: string,
  payload: {
    status: LogisticsStatus;
    assigned_handler_name?: string;
    assigned_handler_contact?: string;
    pickup_proof_ref?: string;
    delivery_proof_ref?: string;
    notes?: string;
  }
): Promise<AdminOrderDetail> {
  return apiRequest<AdminOrderDetail>(`/admin/orders/${orderId}/logistics`, {
    ...baseOpts(),
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
