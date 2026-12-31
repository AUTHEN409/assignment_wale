import { describe, expect, it, vi, beforeEach } from "vitest";

const apiRequestMock = vi.fn();

vi.mock("@/lib/api/client", () => ({
  apiRequest: (...args: unknown[]) => apiRequestMock(...args),
}));

import {
  buildReportExportUrl,
  fetchAdminFinanceAnalytics,
  fetchClientAnalytics,
  fetchVendorAnalytics,
} from "./analytics";

describe("analytics API client", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    apiRequestMock.mockResolvedValue({});
  });

  it("calls role-specific analytics endpoints with optional date filters", async () => {
    await fetchAdminFinanceAnalytics("2026-01-01", "2026-12-31");
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/analytics/admin/finance?start_date=2026-01-01&end_date=2026-12-31",
    );

    await fetchClientAnalytics();
    expect(apiRequestMock).toHaveBeenCalledWith("/analytics/client/overview");

    await fetchVendorAnalytics();
    expect(apiRequestMock).toHaveBeenCalledWith("/analytics/vendor/overview");

    const url = buildReportExportUrl("orders", "xlsx", "2026-01-01");
    expect(url).toContain("/analytics/reports/export?");
    expect(url).toContain("report_type=orders");
    expect(url).toContain("format=xlsx");
  });
});
