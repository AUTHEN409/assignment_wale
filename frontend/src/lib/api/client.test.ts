import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClientError, apiRequest } from "@/lib/api/client";

describe("apiRequest", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns parsed JSON on a successful response", async () => {
    const mockPayload = { status: "ok", version: "0.1.0" };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(mockPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
    );

    const result = await apiRequest<typeof mockPayload>("/health", {
      baseUrl: "http://localhost:8000/api/v1",
    });

    expect(result).toEqual(mockPayload);
    expect(fetch).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/health",
      expect.objectContaining({
        cache: "no-store",
      })
    );
  });

  it("normalizes backend error envelopes on HTTP failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error_code: "HTTP_404",
            message: "Not found",
            request_id: "req-123",
          }),
          { status: 404 }
        )
      )
    );

    await expect(
      apiRequest("/missing", { baseUrl: "http://localhost:8000/api/v1" })
    ).rejects.toMatchObject({
      name: "ApiClientError",
      kind: "http",
      status: 404,
      code: "HTTP_404",
      requestId: "req-123",
    });
  });

  it("throws a normalized network error when backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    let caught: unknown;
    try {
      await apiRequest("/health", { baseUrl: "http://localhost:8000/api/v1" });
    } catch (error) {
      caught = error;
    }

    expect(caught).toBeInstanceOf(ApiClientError);
    expect((caught as ApiClientError).kind).toBe("network");
    expect((caught as ApiClientError).code).toBe("BACKEND_UNAVAILABLE");
  });
});
