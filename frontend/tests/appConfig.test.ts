import { describe, expect, it } from "vitest";

import { needsApiKey, quotaMessage } from "../lib/appConfig";
import type { AppConfig } from "../types";

const base: AppConfig = {
  mode: "local",
  provider: "gemini",
  model: "gemini-2.5-flash",
  model_available: true,
  model_message: "OK",
  server_key_configured: false,
  demo_available: false,
  guest_limit: 10,
  remaining: null,
  provider_available: true,
};

describe("needsApiKey", () => {
  it("asks for a key in local mode without a server key", () => {
    expect(needsApiKey(null)).toBe(true);
    expect(needsApiKey(base)).toBe(true);
  });

  it("never asks for a key in demo mode or when the server has one", () => {
    expect(needsApiKey({ ...base, mode: "demo", demo_available: true })).toBe(false);
    expect(needsApiKey({ ...base, server_key_configured: true })).toBe(false);
  });
});

describe("quotaMessage", () => {
  it("explains the 10 free generations in demo mode", () => {
    const demo: AppConfig = { ...base, mode: "demo", demo_available: true };
    expect(quotaMessage(demo, null)).toContain("10 generaciones gratuitas");
    expect(quotaMessage(demo, 4)).toContain("Te quedan 4 de 10");
    expect(quotaMessage(demo, 0)).toContain("Has agotado");
    expect(quotaMessage({ ...demo, demo_available: false }, null)).toContain(
      "no está disponible temporalmente",
    );
  });

  it("does not promise free usage in local mode", () => {
    expect(quotaMessage(base, null)).toBe("");
    expect(quotaMessage({ ...base, server_key_configured: true }, null)).toContain(
      "clave privada",
    );
  });
});
