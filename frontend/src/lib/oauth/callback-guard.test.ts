import { describe, expect, it } from "vitest";

import { claimOAuthCallbackAttempt } from "@/lib/oauth/callback-guard";

describe("claimOAuthCallbackAttempt", () => {
  it("allows the first attempt and blocks duplicate StrictMode calls for the same pair", () => {
    const ref = { current: null as string | null };

    expect(claimOAuthCallbackAttempt(ref, "code-123", "state-abc")).toBe(true);
    expect(claimOAuthCallbackAttempt(ref, "code-123", "state-abc")).toBe(false);
  });

  it("allows a legitimate retry when new OAuth callback parameters arrive", () => {
    const ref = { current: null as string | null };

    expect(claimOAuthCallbackAttempt(ref, "code-1", "state-1")).toBe(true);
    expect(claimOAuthCallbackAttempt(ref, "code-2", "state-2")).toBe(true);
    expect(claimOAuthCallbackAttempt(ref, "code-2", "state-2")).toBe(false);
  });
});
