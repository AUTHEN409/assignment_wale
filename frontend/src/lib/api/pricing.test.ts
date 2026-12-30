import { describe, expect, it } from "vitest";

import { formatMoney, PRICING_MODEL_LABELS } from "@/lib/api/pricing";

describe("pricing helpers", () => {
  it("formats monetary strings with exact 2 decimals", () => {
    expect(formatMoney("1250.5", "INR")).toBe("INR 1250.50");
    expect(formatMoney(0, "USD")).toBe("USD 0.00");
    expect(formatMoney(null)).toBe("—");
  });

  it("defines labels for all 5 supported pricing models", () => {
    expect(Object.keys(PRICING_MODEL_LABELS)).toEqual([
      "FIXED",
      "PER_PAGE",
      "PER_WORD",
      "PER_HOUR",
      "CUSTOM_QUOTE",
    ]);
  });
});
