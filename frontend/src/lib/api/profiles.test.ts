import { describe, expect, it } from "vitest";

import {
  CONFIGURABLE_SUBJECTS,
  getMediaContentUrl,
  WORK_PREFERENCE_OPTIONS,
} from "@/lib/api/profiles";

describe("profile helpers", () => {
  it("builds private media content URLs using the API base path", () => {
    const url = getMediaContentUrl("abc-123");
    expect(url.endsWith("/media/abc-123/content")).toBe(true);
  });

  it("exposes expected configurable subjects and work preferences", () => {
    expect(CONFIGURABLE_SUBJECTS).toContain("Mathematics");
    expect(CONFIGURABLE_SUBJECTS).toContain("Computer Science");
    expect(WORK_PREFERENCE_OPTIONS.map((o) => o.value)).toEqual([
      "HANDWRITTEN_WORK",
      "DIGITAL_TYPING",
      "EDITING",
      "FORMATTING",
      "TUTORING",
      "TRANSCRIPTION",
    ]);
  });
});
