import { describe, expect, it } from "vitest";

import {
  buildListQuery,
  describeEventSource,
  describeEventStatus,
  eventReimportable,
  formatEventDate,
  isValidPatternId,
  parseTagList,
  previewSize,
  stripAccents,
  suggestionFromPrompt,
} from "../lib/library";
import type { LearningEvent, Pattern } from "../types";

function pattern(overrides: Partial<Pattern> = {}): Pattern {
  return {
    id: "vegetation-tree-oak",
    category: "vegetation",
    resolutions: [16, 32, 64],
    palette: ["#8B4513"],
    structure: { size: 16, commands: [{ type: "pixel", x: 0, y: 0, color: "#8B4513" }] },
    tags: ["árbol"],
    version: 1,
    origin: "manual",
    quality_estimated: 80,
    ...overrides,
  };
}

function event(overrides: Partial<LearningEvent> = {}): LearningEvent {
  return {
    id: "evt-1",
    source: "rating",
    status: "pending",
    pattern_id: "vegetation-tree-oak",
    pattern: null,
    notes: null,
    created_at: "2026-12-10T01:34:25+00:00",
    ...overrides,
  };
}

describe("library ids", () => {
  it("accepts backend-compatible slugs and rejects the rest", () => {
    expect(isValidPatternId("vegetation-tree-oak")).toBe(true);
    expect(isValidPatternId("patron_2")).toBe(true);
    expect(isValidPatternId("Upper")).toBe(false);
    expect(isValidPatternId("-starts")).toBe(false);
    expect(isValidPatternId("../escape")).toBe(false);
    expect(isValidPatternId("")).toBe(false);
  });

  it("suggests a valid slug from a free description", () => {
    expect(suggestionFromPrompt("Árbol antiguo de fantasía!")).toBe(
      "arbol-antiguo-de-fantasia",
    );
    expect(suggestionFromPrompt("  123 rocas  ")).toBe("123-rocas");
    expect(suggestionFromPrompt("¡!¿?")).toBe("patron");
    expect(suggestionFromPrompt("a".repeat(80)).length).toBeLessThanOrEqual(64);
    expect(isValidPatternId(suggestionFromPrompt("Árbol antiguo"))).toBe(true);
  });
});

describe("parseTagList", () => {
  it("trims, lowercases and deduplicates including accent variants", () => {
    expect(parseTagList("  Árbol , ARBOL , bosque ,, tronco ")).toEqual([
      "árbol",
      "bosque",
      "tronco",
    ]);
  });

  it("drops empty, oversized and excess tags", () => {
    expect(parseTagList("")).toEqual([]);
    expect(parseTagList("x".repeat(33) + ", válida")).toEqual(["válida"]);
    const many = Array.from({ length: 20 }, (_, i) => `tag${i}`).join(",");
    expect(parseTagList(many)).toHaveLength(16);
  });
});

describe("stripAccents", () => {
  it("folds accents so searches and dedup match the backend", () => {
    expect(stripAccents("iluminación")).toBe("iluminacion");
    expect(stripAccents("Árbol")).toBe("Arbol");
  });
});

describe("buildListQuery", () => {
  it("builds a deterministic query string", () => {
    expect(buildListQuery({})).toBe("");
    expect(buildListQuery({ query: "  árbol  " })).toBe("?q=%C3%A1rbol");
    expect(buildListQuery({ category: "vegetation", resolution: 16 })).toBe(
      "?category=vegetation&resolution=16",
    );
    expect(
      buildListQuery({ query: "roca", category: "terrain", resolution: 64 }),
    ).toBe("?q=roca&category=terrain&resolution=64");
  });

  it("ignores blank filters", () => {
    expect(buildListQuery({ query: "   ", category: "", resolution: "" })).toBe("");
  });
});

describe("previewSize", () => {
  it("uses the first supported resolution", () => {
    expect(previewSize(pattern())).toBe(16);
    expect(previewSize(pattern({ resolutions: [64] }))).toBe(64);
  });
});

describe("event labels", () => {
  it("describes sources and statuses in Spanish", () => {
    expect(describeEventSource("manual_edit")).toBe("Edición manual");
    expect(describeEventSource("rating")).toBe("Valoración");
    expect(describeEventStatus("accepted")).toBe("Aceptado");
    expect(describeEventStatus("rejected")).toBe("Rechazado");
    expect(describeEventStatus("pending")).toBe("Pendiente");
  });

  it("formats timestamps deterministically without locale APIs", () => {
    expect(formatEventDate("2026-12-10T01:34:25+00:00")).toBe("10/12/2026 01:34");
    expect(formatEventDate("2026-01-05T23:09:00Z")).toBe("05/01/2026 23:09");
    expect(formatEventDate("no-fecha")).toBe("no-fecha");
  });

  it("marks only rejected events with a full copy as reimportable", () => {
    expect(eventReimportable(event())).toBe(false);
    expect(eventReimportable(event({ status: "rejected" }))).toBe(false);
    expect(
      eventReimportable(event({ status: "rejected", pattern: pattern() })),
    ).toBe(true);
    expect(
      eventReimportable(event({ status: "accepted", pattern: pattern() })),
    ).toBe(false);
  });
});
