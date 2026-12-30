import { describe, expect, it, vi, beforeEach } from "vitest";

const apiRequestMock = vi.fn();

vi.mock("@/lib/api/client", () => ({
  apiRequest: (...args: unknown[]) => apiRequestMock(...args),
}));

import {
  fetchAdminFinanceSummary,
  fetchVendorEarnings,
  markAdminRefundPaid,
  recordAdminPayout,
  updateVendorPayoutAccount,
  verifyAdminRefundDestination,
} from "./accounting";

describe("accounting API client", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    apiRequestMock.mockResolvedValue({});
  });

  it("calls vendor earnings and payout account endpoints", async () => {
    await fetchVendorEarnings();
    expect(apiRequestMock).toHaveBeenCalledWith("/vendor/earnings");

    await updateVendorPayoutAccount({
      preferred_method: "UPI",
      upi_id: "writer@upi",
    });
    expect(apiRequestMock).toHaveBeenCalledWith("/vendor/payout-account", {
      method: "PUT",
      body: JSON.stringify({ preferred_method: "UPI", upi_id: "writer@upi" }),
    });
  });

  it("calls admin finance summary, payout recording, and refund mark-paid endpoints", async () => {
    await fetchAdminFinanceSummary();
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/finance/summary");

    await recordAdminPayout({
      vendor_profile_id: "vendor-1",
      amount: "900.00",
      payment_method: "UPI",
      transaction_reference: "UTR123456789",
    });
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/finance/payouts", {
      method: "POST",
      body: JSON.stringify({
        vendor_profile_id: "vendor-1",
        amount: "900.00",
        payment_method: "UPI",
        transaction_reference: "UTR123456789",
      }),
    });

    await verifyAdminRefundDestination("refund-1", "Verified against client payment source.");
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/admin/finance/refunds/refund-1/verify-destination",
      {
        method: "POST",
        body: JSON.stringify({
          verification_note: "Verified against client payment source.",
        }),
      },
    );

    await markAdminRefundPaid("refund-1", {
      transaction_reference: "REFUTR987654",
      review_reason: "Refund sent manually",
    });
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/finance/refunds/refund-1/mark-paid", {
      method: "POST",
      body: JSON.stringify({
        transaction_reference: "REFUTR987654",
        review_reason: "Refund sent manually",
      }),
    });
  });
});
