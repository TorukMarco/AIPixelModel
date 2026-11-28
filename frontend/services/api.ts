import type {
  ApiErrorBody,
  GeneratedImage,
  GenerateRequest,
} from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class PixelForgeApiError extends Error {
  readonly code?: string;

  constructor(message: string, code?: string) {
    super(message);
    this.name = "PixelForgeApiError";
    this.code = code;
  }
}

export async function generatePixelArt(
  request: GenerateRequest,
): Promise<GeneratedImage> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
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
      error?.message ?? "No se pudo generar el dibujo. Inténtalo de nuevo.",
      error?.code,
    );
  }

  if (
    !data ||
    typeof (data as GeneratedImage).image_base64 !== "string" ||
    typeof (data as GeneratedImage).width !== "number" ||
    typeof (data as GeneratedImage).height !== "number" ||
    typeof (data as GeneratedImage).filename !== "string"
  ) {
    throw new PixelForgeApiError(
      "El backend devolvió una respuesta incompleta. Inténtalo de nuevo.",
    );
  }

  if ((data as GeneratedImage).width > 64 || (data as GeneratedImage).height > 64) {
    throw new PixelForgeApiError(
      "El dibujo generado supera el límite de 64 × 64 píxeles.",
    );
  }

  return data as GeneratedImage;
}
