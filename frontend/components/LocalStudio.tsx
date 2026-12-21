"use client";

import type { ReactNode } from "react";

import EditorPanel from "@/components/EditorPanel";
import GenerationForm from "@/components/GenerationForm";
import type { PixelForgeController } from "@/hooks/usePixelForge";

/** Full local experience: own key, advanced settings and complete editor. */
export default function LocalStudio({
  controller,
  notice,
  loading,
  children,
}: {
  controller: PixelForgeController;
  notice: string | null;
  loading: boolean;
  /** Pattern library and learning panels (feature line), rendered inside the card. */
  children?: ReactNode;
}) {
  return (
    <main className="page">
      <section className="app-card" aria-labelledby="app-title">
        <header className="app-header">
          <h1 id="app-title">Pixel Forge AI · Local Studio</h1>
          <p>Crea y edita pixel art ambiental con tu propia API key.</p>
        </header>

        <div className="local-controls">
          <div className="field">
            <label htmlFor="api-key">API key de tu IA</label>
            <input
              id="api-key"
              type="password"
              value={controller.apiKey}
              onChange={(event) => controller.setApiKey(event.target.value)}
              placeholder={controller.hasKey ? "Clave cargada en esta sesión" : "Pega aquí tu API key"}
              autoComplete="off"
              spellCheck={false}
              disabled={controller.busy || loading}
            />
            {controller.hasKey && (
              <p className="key-status">
                Clave cargada solo en esta sesión. Se olvida al cerrar o recargar.
              </p>
            )}
          </div>

          {notice && (
            <p className="error-message" role="status">
              {notice}
            </p>
          )}

          <GenerationForm controller={controller} loading={loading} />
        </div>

        <EditorPanel controller={controller} />
        {children}
      </section>
    </main>
  );
}
