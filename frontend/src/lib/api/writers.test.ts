import { describe, expect, it } from "vitest";

import { buildWriterQueryParams, SORT_OPTIONS } from "@/lib/api/writers";

describe("writer marketplace query helpers", () => {
  it("serializes active search, filters, sort, and page cleanly", () => {
    const qs = buildWriterQueryParams({
      search: "physics",
      subject: "Physics",
      language: "English",
      work_type: "HANDWRITTEN_WORK",
      availability: "AVAILABLE",
      verified: "true",
      sort: "experience_desc",
      page: 2,
      page_size: 12,
    });

    expect(qs).toContain("search=physics");
    expect(qs).toContain("subject=Physics");
    expect(qs).toContain("language=English");
    expect(qs).toContain("work_type=HANDWRITTEN_WORK");
    expect(qs).toContain("availability=AVAILABLE");
    expect(qs).toContain("verified=true");
    expect(qs).toContain("sort=experience_desc");
    expect(qs).toContain("page=2");
    expect(qs).not.toContain("page_size=12");
  });

  it("omits empty and default values", () => {
    const qs = buildWriterQueryParams({
      search: "   ",
      subject: "",
      sort: "recent",
      page: 1,
      page_size: 12,
    });
    expect(qs).toBe("");
    expect(SORT_OPTIONS.length).toBe(5);
  });
});
