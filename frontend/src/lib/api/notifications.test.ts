import { describe, expect, it, vi, beforeEach } from "vitest";

const apiRequestMock = vi.fn();

vi.mock("@/lib/api/client", () => ({
  apiRequest: (...args: unknown[]) => apiRequestMock(...args),
}));

import {
  fetchNotifications,
  fetchUnreadNotificationCount,
  markAllNotificationsRead,
  markNotificationRead,
} from "./notifications";
import {
  fetchAdminWriterBalances,
  fetchClientOrderRefunds,
  requestClientRefund,
} from "./accounting";

describe("Phase 10 notifications & ops API clients", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    apiRequestMock.mockResolvedValue({});
  });

  it("calls notification list, unread count, mark read, and read-all endpoints", async () => {
    await fetchNotifications(2, 10, true);
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/notifications?page=2&page_size=10&unread_only=true",
    );

    await fetchUnreadNotificationCount();
    expect(apiRequestMock).toHaveBeenCalledWith("/notifications/unread-count");

    await markNotificationRead("n-1");
    expect(apiRequestMock).toHaveBeenCalledWith("/notifications/n-1/read", {
      method: "POST",
    });

    await markAllNotificationsRead();
    expect(apiRequestMock).toHaveBeenCalledWith("/notifications/read-all", {
      method: "POST",
    });
  });

  it("calls writer balance selector and client refund endpoints", async () => {
    await fetchAdminWriterBalances("Alpha");
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/finance/writer-balances?search=Alpha");

    await fetchClientOrderRefunds("ord-1");
    expect(apiRequestMock).toHaveBeenCalledWith("/client/orders/ord-1/refunds");

    await requestClientRefund("ord-1", {
      order_id: "ord-1",
      payment_id: "pay-1",
      amount: "100.00",
      payment_method: "UPI",
      reason: "Partial refund",
      destination_type: "ORIGINAL_SOURCE",
      destination_ownership_confirmed: true,
    });
    expect(apiRequestMock).toHaveBeenCalledWith("/client/orders/ord-1/refunds", {
      method: "POST",
      body: JSON.stringify({
        order_id: "ord-1",
        payment_id: "pay-1",
        amount: "100.00",
        payment_method: "UPI",
        reason: "Partial refund",
        destination_type: "ORIGINAL_SOURCE",
        destination_ownership_confirmed: true,
      }),
    });
  });
});
