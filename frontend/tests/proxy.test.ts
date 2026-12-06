import { describe, expect, it } from "vitest";

import { FORWARDED_HEADER_BLOCKLIST, proxyTarget } from "../lib/proxy";

describe("same-origin BFF target", () => {
  it("builds the backend URL from path segments", () => {
    expect(proxyTarget("http://127.0.0.1:8000/", ["generate"], "")).toBe(
      "http://127.0.0.1:8000/api/generate",
    );
    expect(proxyTarget("http://127.0.0.1:8000", ["models", "gpt-4o"], "?a=1")).toBe(
      "http://127.0.0.1:8000/api/models/gpt-4o?a=1",
    );
  });

  it("uses a safe default when no backend URL is configured", () => {
    expect(proxyTarget("", ["config"], "")).toBe("http://127.0.0.1:8000/api/config");
  });

  it("does not forward hop-by-hop headers", () => {
    expect(FORWARDED_HEADER_BLOCKLIST.has("host")).toBe(true);
    expect(FORWARDED_HEADER_BLOCKLIST.has("content-length")).toBe(true);
    expect(FORWARDED_HEADER_BLOCKLIST.has("cookie")).toBe(false);
  });
});
