import { apiRequest } from "@/lib/api/client";

export interface OrderReviewDetail {
  id: string;
  order_id: string;
  vendor_profile_id: string;
  rating: number;
  comment: string | null;
  vendor_reply: string | null;
  vendor_replied_at: string | null;
  is_hidden: boolean;
  moderation_reason: string | null;
  can_edit: boolean;
  edit_window_ends_at: string;
  created_at: string;
  updated_at: string;
}

export interface PublicOrderReviewItem {
  id: string;
  reviewer_label: string;
  rating: number;
  comment: string | null;
  vendor_reply: string | null;
  vendor_replied_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublicWriterReviewsPage {
  vendor_id: string;
  average_rating: number | null;
  review_count: number;
  items: PublicOrderReviewItem[];
  total: number;
  page: number;
  page_size: number;
}

export function fetchOrderReview(orderId: string) {
  return apiRequest<OrderReviewDetail | null>(`/orders/${orderId}/review`);
}

export function createOrderReview(orderId: string, payload: { rating: number; comment?: string }) {
  return apiRequest<OrderReviewDetail>(`/orders/${orderId}/review`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateOrderReview(
  orderId: string,
  payload: { rating?: number; comment?: string | null },
) {
  return apiRequest<OrderReviewDetail>(`/orders/${orderId}/review`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchPublicWriterReviews(vendorId: string, page = 1, pageSize = 10) {
  return apiRequest<PublicWriterReviewsPage>(
    `/writers/${vendorId}/reviews?page=${page}&page_size=${pageSize}`,
  );
}

export function replyToVendorReview(reviewId: string, reply: string) {
  return apiRequest<OrderReviewDetail>(`/vendor/reviews/${reviewId}/reply`, {
    method: "POST",
    body: JSON.stringify({ reply }),
  });
}

export function fetchAdminReviews(hiddenOnly = false) {
  return apiRequest<OrderReviewDetail[]>(`/admin/reviews?hidden_only=${hiddenOnly}`);
}

export function moderateAdminReview(reviewId: string, isHidden: boolean, reason: string) {
  return apiRequest<OrderReviewDetail>(`/admin/reviews/${reviewId}/moderate`, {
    method: "POST",
    body: JSON.stringify({ is_hidden: isHidden, reason }),
  });
}
