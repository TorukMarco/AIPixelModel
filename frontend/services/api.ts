import type {
  ApiErrorBody,
  AppConfig,
  GeneratedImage,
  GenerateRequest,
  ModifyRequest,
  ModifyResponse,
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
