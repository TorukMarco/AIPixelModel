import { describe, expect, it } from "vitest";

import { resolveApiKey, resolveSessionApiKey, shouldClearSessionKey } from "../lib/sessionKey";

describe("clave en memoria de sesión", () => {
  it("usa la clave recién pegada", () => {
    expect(resolveApiKey("  nueva-clave  ", "clave-anterior")).toBe("nueva-clave");
  });

  it("reutiliza la clave cargada cuando el campo está vacío", () => {
    expect(resolveApiKey("", "clave-guardada")).toBe("clave-guardada");
  });

  it("devuelve null si no hay clave en ningún sitio", () => {
    expect(resolveApiKey("   ", null)).toBeNull();
    expect(resolveApiKey("   ", "   ")).toBeNull();
  });
});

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
