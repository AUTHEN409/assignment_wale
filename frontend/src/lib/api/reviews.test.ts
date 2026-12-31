import { afterEach, describe, expect, it, vi } from "vitest";

import {
  createOrderReview,
  fetchPublicWriterReviews,
  moderateAdminReview,
  updateOrderReview,
} from "./reviews";

describe("reviews API client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("calls order review create and 7-day PATCH endpoints", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () => new Response(JSON.stringify({ id: "r1" }), { status: 200 }));

    await createOrderReview("ord-1", { rating: 5, comment: "Great work" });
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain("/orders/ord-1/review");
    expect((fetchMock.mock.calls[0]?.[1] as RequestInit).method).toBe("POST");

    await updateOrderReview("ord-1", { rating: 4, comment: "Updated" });
    expect(String(fetchMock.mock.calls[1]?.[0])).toContain("/orders/ord-1/review");
    expect((fetchMock.mock.calls[1]?.[1] as RequestInit).method).toBe("PATCH");
  });

  it("calls public writer reviews and admin moderation endpoints", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async () =>
        new Response(JSON.stringify({ items: [], review_count: 0 }), { status: 200 }),
      );

    await fetchPublicWriterReviews("v-1", 2, 10);
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain("/writers/v-1/reviews?page=2&page_size=10");

    await moderateAdminReview("r-1", true, "Policy violation");
    expect(String(fetchMock.mock.calls[1]?.[0])).toContain("/admin/reviews/r-1/moderate");
    expect((fetchMock.mock.calls[1]?.[1] as RequestInit).method).toBe("POST");
  });
});
