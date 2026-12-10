import { describe, expect, it } from "vitest";

import { resolveSessionApiKey, shouldClearSessionKey } from "../lib/sessionKey";

describe("sessionKey", () => {
  it("uses typed key first and falls back to in-memory session key", () => {
    expect(resolveSessionApiKey("  sk-new  ", "sk-old")).toBe("sk-new");
    expect(resolveSessionApiKey("   ", "sk-old")).toBe("sk-old");
    expect(resolveSessionApiKey("", "")).toBeNull();
  });

  it("clears the in-memory key only on invalid_api_key errors", () => {
    expect(shouldClearSessionKey("invalid_api_key")).toBe(true);
    expect(shouldClearSessionKey("quota_exceeded")).toBe(false);
    expect(shouldClearSessionKey(undefined)).toBe(false);
  });
});
