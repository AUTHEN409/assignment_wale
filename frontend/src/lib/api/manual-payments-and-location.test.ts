import { describe, expect, it, vi } from "vitest";

import { discoverNearbyWriters } from "@/lib/api/locations";
import { PAYMENT_STATUS_LABELS, listClientPayments } from "@/lib/api/manual-payments";

describe("manual payments & location API clients", () => {
  it("defines clear manual payment status labels", () => {
    expect(PAYMENT_STATUS_LABELS.SUBMITTED).toBe("Payment Submitted");
    expect(PAYMENT_STATUS_LABELS.UNDER_REVIEW).toBe("Under Admin Verification");
    expect(PAYMENT_STATUS_LABELS.SUCCEEDED).toBe("Payment Verified");
    expect(PAYMENT_STATUS_LABELS.REJECTED).toBe("Payment Rejected");
  });

  it("queries nearby writers and client payments with credentials include", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ active_cities: ["Indore"], radius_km_used: 5, total: 0, items: [] }),
    }) as Response);

    await discoverNearbyWriters({ area: "Vijay Nagar", pin_code: "452010" });
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/writers/nearby?area=Vijay+Nagar&pin_code=452010"),
      expect.objectContaining({ method: "GET" })
    );

    await listClientPayments({ status: "SUBMITTED" });
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/client/payments?status=SUBMITTED"),
      expect.objectContaining({ credentials: "include", method: "GET" })
    );

    fetchSpy.mockRestore();
  });
});
