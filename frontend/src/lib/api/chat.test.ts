import { describe, expect, it, vi } from "vitest";

import {
  CHANNEL_LABELS,
  formatBytes,
  getOrderFileDownloadUrl,
  listOrderConversations,
  sendConversationMessage,
} from "@/lib/api/chat";

describe("chat API client", () => {
  it("defines labels for all three required conversation channels", () => {
    expect(Object.keys(CHANNEL_LABELS)).toEqual([
      "CLIENT_VENDOR_ADMIN_GROUP",
      "ADMIN_CLIENT",
      "ADMIN_VENDOR",
    ]);
  });

  it("formats file sizes and builds authenticated download URLs", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(2 * 1024 * 1024)).toBe("2.00 MB");
    expect(getOrderFileDownloadUrl("file-123")).toContain("/order-files/file-123/download");
  });

  it("calls chat endpoints with credentials include", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({
      ok: true,
      status: 200,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => [],
    }) as Response);

    await listOrderConversations("ord-1");
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/orders/ord-1/conversations"),
      expect.objectContaining({ credentials: "include", method: "GET" })
    );

    await sendConversationMessage("conv-1", "Hello");
    const [url, init] = fetchSpy.mock.calls[1] as [string, RequestInit];
    expect(url).toContain("/conversations/conv-1/messages");
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("include");

    fetchSpy.mockRestore();
  });
});
