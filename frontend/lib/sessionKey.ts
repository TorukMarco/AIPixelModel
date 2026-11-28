/** In-memory API key resolution for the current page session only. */

/** A newly typed key replaces the stored one; otherwise the stored key is reused. */
export function resolveApiKey(
  typed: string,
  stored: string | null,
): string | null {
  const trimmed = typed.trim();
  if (trimmed) return trimmed;
  return stored?.trim() || null;
}
