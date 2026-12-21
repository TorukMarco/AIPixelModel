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

/** Resolve the active API key strictly from React in-memory state (never persisted). */
export function resolveSessionApiKey(inputKey: string, sessionKey: string): string | null {
  const typed = inputKey.trim();
  if (typed) return typed;
  const cached = sessionKey.trim();
  return cached || null;
}

/** Clear the in-memory key automatically only when the provider rejects it as invalid. */
export function shouldClearSessionKey(errorCode?: string): boolean {
  return errorCode === "invalid_api_key";
}
