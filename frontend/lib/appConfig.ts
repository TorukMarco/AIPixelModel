import type { AppConfig } from "@/types";

/** Whether the UI must ask the visitor for a key. */
export function needsApiKey(config: AppConfig | null): boolean {
  if (config === null) return true; // until config loads, keep the field visible
  return config.mode !== "demo" && !config.server_key_configured;
}

/** Short, honest status shown below the controls. */
export function quotaMessage(config: AppConfig | null, remaining: number | null): string {
  if (!config || config.mode !== "demo") {
    if (config?.server_key_configured) {
      return "El backend usa la clave privada configurada; no hace falta pegar una clave aquí.";
    }
    return "";
  }
  if (!config.demo_available) {
    return "La demo no está disponible temporalmente. Vuelve a intentarlo más tarde.";
  }
  if (remaining === 0) {
    return "Has agotado tus generaciones gratuitas. Puedes instalar el proyecto con tu propia API key.";
  }
  if (remaining === null) {
    return `Modo demo: ${config.guest_limit} generaciones gratuitas por visitante.`;
  }
  return `Te quedan ${remaining} de ${config.guest_limit} generaciones gratuitas.`;
}
