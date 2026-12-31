import { describe, expect, it, vi, beforeEach } from "vitest";

const apiRequestMock = vi.fn();

vi.mock("@/lib/api/client", () => ({
  apiRequest: (...args: unknown[]) => apiRequestMock(...args),
}));

import {
  fetchAdminAuditLogs,
  fetchAdminOverview,
  fetchAdminUsers,
  updateAdminUserStatus,
  upsertAdminSetting,
} from "./admin-ops";

describe("admin-ops API client", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    apiRequestMock.mockResolvedValue({});
  });

  it("calls overview, users, status toggle, settings, and audit logs endpoints", async () => {
    await fetchAdminOverview();
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/overview");

    await fetchAdminUsers({ search: "Alice", role: "CLIENT", page: 2, page_size: 10 });
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/admin/users?search=Alice&role=CLIENT&page=2&page_size=10",
    );

    await updateAdminUserStatus("u-1", false, "Violation");
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/users/u-1/status", {
      method: "PATCH",
      body: JSON.stringify({ is_active: false, reason: "Violation" }),
    });

    await upsertAdminSetting("feature_flags", { indore_only: true }, "Toggle");
    expect(apiRequestMock).toHaveBeenCalledWith("/admin/settings/feature_flags", {
      method: "PUT",
      body: JSON.stringify({ value_json: { indore_only: true }, description: "Toggle" }),
    });

    await fetchAdminAuditLogs({ action: "USER_SUSPENDED", limit: 25 });
    expect(apiRequestMock).toHaveBeenCalledWith(
      "/admin/audit-logs?action=USER_SUSPENDED&limit=25",
    );
  });
});
