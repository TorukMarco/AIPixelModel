import type {
  LearningEvent,
  LearningSource,
  LearningStatus,
  Pattern,
  PatternCategory,
  Resolution,
} from "@/types";

/** Mirror of the backend slug rule (PATTERN_ID_PATTERN). */
export const PATTERN_ID_REGEX = /^[a-z0-9][a-z0-9_-]{0,63}$/;

export const PATTERN_CATEGORIES: readonly PatternCategory[] = [
  "silhouette",
  "character",
  "head_face",
  "eyes_expression",
  "limbs",
  "object",
  "weapon_tool",
  "vegetation",
  "terrain",
  "texture",
  "shading_lighting",
  "palette",
  "cluster",
];

export const LEARNING_SOURCES: readonly LearningSource[] = [
  "manual_edit",
  "reference",
  "generated",
  "correction",
  "rating",
];

export const LEARNING_INPUT_SOURCES: readonly LearningSource[] = [
  "manual_edit",
  "reference",
  "generated",
  "correction",
];

export const LEARNING_STATUSES: readonly LearningStatus[] = [
  "accepted",
  "rejected",
  "pending",
];

export function isValidPatternId(id: string): boolean {
  return PATTERN_ID_REGEX.test(id);
}

/** Accent-insensitive, matching the backend's tag normalization. */
export function stripAccents(value: string): string {
  return value.normalize("NFD").replace(/\p{M}/gu, "");
}

/** Split a comma-separated tag list: trimmed, lowercased, deduplicated. */
export function parseTagList(raw: string): string[] {
  const seen = new Set<string>();
  const tags: string[] = [];
  for (const piece of raw.split(",")) {
    const tag = piece.trim().toLowerCase();
    if (!tag || tag.length > 32) continue;
    const key = stripAccents(tag);
    if (seen.has(key)) continue;
    seen.add(key);
    tags.push(tag);
  }
  return tags.slice(0, 16);
}

/** Deterministic, locale-free list query ("" when there is nothing to filter). */
export function buildListQuery(params: {
  query?: string;
  category?: PatternCategory | "";
  resolution?: Resolution | "";
}): string {
  const search = new URLSearchParams();
  const query = params.query?.trim();
  if (query) search.set("q", query);
  if (params.category) search.set("category", params.category);
  if (params.resolution) search.set("resolution", String(params.resolution));
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** Preview at the first resolution the pattern supports. */
export function previewSize(pattern: Pattern): Resolution {
  return pattern.resolutions[0] ?? pattern.structure.size;
}

/** Suggest a valid slug for a new pattern id from a free description. */
export function suggestionFromPrompt(prompt: string): string {
  const slug = stripAccents(prompt)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64)
    .replace(/-+$/g, "");
  if (!slug || !/^[a-z0-9]/.test(slug)) return "patron";
  return slug;
}

export function describeEventSource(source: LearningSource): string {
  switch (source) {
    case "manual_edit":
      return "Edición manual";
    case "reference":
      return "Referencia";
    case "generated":
      return "Generado";
    case "correction":
      return "Corrección";
    case "rating":
      return "Valoración";
  }
}

export function describeEventStatus(status: LearningStatus): string {
  switch (status) {
    case "accepted":
      return "Aceptado";
    case "rejected":
      return "Rechazado";
    case "pending":
      return "Pendiente";
  }
}

/**
 * Format "2026-12-10T01:34:25+00:00" as "10/12/2026 01:34" without locale
 * APIs, so the output is deterministic in tests and everywhere else.
 */
export function formatEventDate(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso);
  if (!match) return iso;
  const [, year, month, day, hour, minute] = match;
  return `${day}/${month}/${year} ${hour}:${minute}`;
}

/** A rejected event with a full copy can be reimported into the library. */
export function eventReimportable(event: LearningEvent): boolean {
  return event.status === "rejected" && event.pattern !== null;
}
