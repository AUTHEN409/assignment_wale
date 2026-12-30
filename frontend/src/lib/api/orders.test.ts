import { describe, expect, it, vi } from "vitest";

import {
  buildOrderQuery,
  clientConfirmOrderCompletion,
  listClientOrders,
} from "@/lib/api/orders";

describe("orders API client", () => {
  it("builds filtered query strings accurately", () => {
    expect(buildOrderQuery({})).toBe("");
    expect(buildOrderQuery({ status: "IN_PROGRESS", search: "AW-2026" })).toBe(
      "?status=IN_PROGRESS&search=AW-2026"
    );
    expect(buildOrderQuery({ overdue: true, page: 2, page_size: 10 })).toBe(
      "?overdue=true&page=2&page_size=10"
    );
  });

  it("uses env apiBaseUrl and credentials include for listings and mutations", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ items: [], total: 0, page: 1, page_size: 20 }),
    }) as Response);

    await listClientOrders({ status: "CONFIRMED" });
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/client/orders?status=CONFIRMED"),
      expect.objectContaining({ credentials: "include", method: "GET" })
    );

    await clientConfirmOrderCompletion("ord-1", "All good");
    const [url, init] = fetchSpy.mock.calls[1] as [string, RequestInit];
    expect(url).toContain("/api/v1/client/orders/ord-1/confirm-completion");
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("include");

    fetchSpy.mockRestore();
  });
});
