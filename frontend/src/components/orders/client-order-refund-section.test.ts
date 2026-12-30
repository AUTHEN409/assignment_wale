import { describe, expect, it } from "vitest";

import { computeRemainingRefundable } from "./client-order-refund-section";

describe("computeRemainingRefundable", () => {
  it("subtracts non-rejected refunds only for the selected payment", () => {
    const payment1 = { id: "pay-1", amount: "500.00" };
    const payment2 = { id: "pay-2", amount: "200.00" };
    const refunds = [
      { payment_id: "pay-1", amount: "150.00", status: "REQUESTED" as const },
      { payment_id: "pay-1", amount: "100.00", status: "PAID" as const },
      { payment_id: "pay-1", amount: "200.00", status: "REJECTED" as const },
      { payment_id: "pay-2", amount: "50.00", status: "APPROVED" as const },
    ];

    expect(computeRemainingRefundable(payment1, refunds)).toBe(250);
    expect(computeRemainingRefundable(payment2, refunds)).toBe(150);
  });

  it("clamps fully refunded payments to 0.00", () => {
    const payment = { id: "pay-1", amount: "300.00" };
    const refunds = [
      { payment_id: "pay-1", amount: "180.00", status: "PAID" as const },
      { payment_id: "pay-1", amount: "120.00", status: "REQUESTED" as const },
    ];

    expect(computeRemainingRefundable(payment, refunds)).toBe(0);
  });
});
