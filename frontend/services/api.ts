import type {
  ApiErrorBody,
  AppConfig,
  ExtractRequest,
  ExtractResponse,
  FromTextRequest,
  GeneratedImage,
  GenerateRequest,
  KeyVerification,
  LearningEvent,
  LearningSource,
  LearningStatus,
  ModifyRequest,
  ModifyResponse,
  Pattern,
  PatternCategory,
  Resolution,
} from "@/types";

// Empty means same-origin: Next.js proxies /api/* to the backend via next.config.ts.
// A cross-origin override is still supported for local development, but then the
// backend must allow that exact origin with credentials.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");

export class PixelForgeApiError extends Error {
  readonly code?: string;

  constructor(message: string, code?: string) {
    super(message);
    this.name = "PixelForgeApiError";
    this.code = code;
  }
}

async function postJson<T>(path: string, body: unknown, fallback: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new PixelForgeApiError(
      "No se pudo conectar con el backend. Comprueba que esté ejecutándose.",
    );
  }

  const data: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const error = (data as ApiErrorBody | null)?.error;
    if (error?.message) {
      throw new PixelForgeApiError(error.message, error.code);
    }
    // Never hide the real cause behind a generic message.
    throw new PixelForgeApiError(`${fallback} (HTTP ${response.status})`, `http_${response.status}`);
  }

  if (!data || typeof data !== "object") {
    throw new PixelForgeApiError("El backend devolvió una respuesta incompleta.");
  }

  return data as T;
}

async function getJson<T>(path: string, fallback: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`);
  } catch {
    throw new PixelForgeApiError(
      "No se pudo conectar con el backend. Comprueba que esté ejecutándose.",
    );
  }

  const data: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const error = (data as ApiErrorBody | null)?.error;
    throw new PixelForgeApiError(error?.message ?? fallback, error?.code);
  }

  if (data === null || data === undefined) {
    throw new PixelForgeApiError("El backend devolvió una respuesta incompleta.");
  }

  return data as T;
}

function checkImage(result: GeneratedImage | ModifyResponse): void {
  if (
    typeof result.image_base64 !== "string" ||
    typeof result.width !== "number" ||
    typeof result.height !== "number" ||
    typeof result.filename !== "string"
  ) {
    throw new PixelForgeApiError(
      "El backend devolvió una respuesta incompleta. Inténtalo de nuevo.",
    );
  }
  if (result.width > 64 || result.height > 64) {
    throw new PixelForgeApiError(
      "El dibujo generado supera el límite de 64 × 64 píxeles.",
    );
  }
}

export async function getAppConfig(): Promise<AppConfig> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/config`, { credentials: "include" });
  } catch {
    throw new PixelForgeApiError(
      "No se pudo conectar con el backend. Comprueba que esté ejecutándose.",
    );
  }
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok || !data || typeof data !== "object") {
    throw new PixelForgeApiError("No se pudo leer la configuración del servidor.");
  }
  return data as AppConfig;
}

export async function generatePixelArt(
  request: GenerateRequest,
): Promise<GeneratedImage> {
  const result = await postJson<GeneratedImage>(
    "/api/generate",
    request,
    "No se pudo generar el dibujo. Inténtalo de nuevo.",
  );
  checkImage(result);
  return result;
}

export async function modifyPixelArt(
  request: ModifyRequest,
): Promise<ModifyResponse> {
  const result = await postJson<ModifyResponse>(
    "/api/modify",
    request,
    "No se pudo aplicar la modificación. Inténtalo de nuevo.",
  );
  checkImage(result);
  return result;
}

// -- Pattern library (FASE 5a) -----------------------------------------------

export interface PatternListParams {
  query?: string;
  category?: PatternCategory | "";
  resolution?: Resolution | "";
  limit?: number;
}

export async function listPatterns(params: PatternListParams = {}): Promise<Pattern[]> {
  const search = new URLSearchParams();
  if (params.query?.trim()) search.set("q", params.query.trim());
  if (params.category) search.set("category", params.category);
  if (params.resolution) search.set("resolution", String(params.resolution));
  if (params.limit) search.set("limit", String(params.limit));
  const qs = search.toString();
  const suffix = qs ? `?${qs}` : "";
  return getJson<Pattern[]>(
    `/api/patterns${suffix}`,
    "No se pudo cargar la biblioteca de patrones.",
  );
}

export async function savePattern(pattern: Pattern): Promise<Pattern> {
  return postJson<Pattern>(
    "/api/patterns",
    pattern,
    "No se pudo guardar el patrón. Inténtalo de nuevo.",
  );
}

export async function deletePattern(id: string): Promise<{ deleted: boolean }> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/patterns/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  } catch {
    throw new PixelForgeApiError(
      "No se pudo conectar con el backend. Comprueba que esté ejecutándose.",
    );
  }
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const error = (data as ApiErrorBody | null)?.error;
    throw new PixelForgeApiError(
      error?.message ?? "No se pudo borrar el patrón.",
      error?.code,
    );
  }
  return { deleted: true };
}

export async function composeFromText(
  request: FromTextRequest,
): Promise<GeneratedImage> {
  const result = await postJson<GeneratedImage>(
    "/api/patterns/from-text",
    request,
    "No se pudo componer desde la biblioteca. Inténtalo de nuevo.",
  );
  checkImage(result);
  return result;
}

export async function composePatterns(
  patterns: { id: string }[],
  size: Resolution,
): Promise<GeneratedImage> {
  const result = await postJson<GeneratedImage>(
    "/api/patterns/compose",
    { patterns, size },
    "No se pudo componer el patrón. Inténtalo de nuevo.",
  );
  checkImage(result);
  return result;
}

// -- Key verification (FASE 5a) ----------------------------------------------

export async function verifyApiKey(request: {
  api_key: string;
  provider?: string;
  model?: string;
}): Promise<KeyVerification> {
  return postJson<KeyVerification>(
    "/api/keys/verify",
    request,
    "No se pudo verificar la API key. Inténtalo de nuevo.",
  );
}

// -- Learning engine (FASE 5a) ------------------------------------------------

export interface LearningListParams {
  source?: LearningSource | "";
  status?: LearningStatus | "";
  pattern_id?: string;
  limit?: number;
}

export async function listLearningEvents(
  params: LearningListParams = {},
): Promise<LearningEvent[]> {
  const search = new URLSearchParams();
  if (params.source) search.set("source", params.source);
  if (params.status) search.set("status", params.status);
  if (params.pattern_id) search.set("pattern_id", params.pattern_id);
  if (params.limit) search.set("limit", String(params.limit));
  const qs = search.toString();
  const suffix = qs ? `?${qs}` : "";
  return getJson<LearningEvent[]>(
    `/api/learning/events${suffix}`,
    "No se pudo cargar el historial de aprendizaje.",
  );
}

export async function extractPattern(
  request: ExtractRequest,
): Promise<ExtractResponse> {
  return postJson<ExtractResponse>(
    "/api/learning/extract",
    request,
    "No se pudo extraer el patrón. Inténtalo de nuevo.",
  );
}

export async function ratePattern(
  id: string,
  status: LearningStatus,
  notes?: string,
): Promise<LearningEvent> {
  return postJson<LearningEvent>(
    `/api/learning/patterns/${encodeURIComponent(id)}/rate`,
    { status, notes },
    "No se pudo registrar la valoración. Inténtalo de nuevo.",
  );
}
