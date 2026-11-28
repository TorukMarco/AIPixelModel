import { describe, expect, it } from "vitest";

import { resolveApiKey } from "../lib/sessionKey";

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
