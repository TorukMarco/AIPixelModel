"use client";

import EditorPanel from "@/components/EditorPanel";
import GenerationForm from "@/components/GenerationForm";
import { quotaMessage } from "@/lib/appConfig";
import type { AppConfig } from "@/types";
import type { PixelForgeController } from "@/hooks/usePixelForge";

/** Public, simplified experience. No key field and no technical settings. */
export default function DemoStudio({
  config,
  controller,
  notice,
  loading,
}: {
  config: AppConfig;
  controller: PixelForgeController;
  notice: string | null;
  loading: boolean;
}) {
  return (
    <main className="page">
      <section className="app-card" aria-labelledby="app-title">
        <header className="app-header">
          <h1 id="app-title">Pixel Forge AI · Demo Studio</h1>
          <p>
            Describe un recurso, dibújalo con IA y edítalo a mano. Sin registro y sin API key.
          </p>
        </header>

        <div className="demo-controls">
          <p className="quota-banner" role="status">
            {quotaMessage(config, controller.remaining)}
          </p>
          {notice && (
            <p className="error-message" role="status">
              {notice}
            </p>
          )}
          <GenerationForm controller={controller} loading={loading} />
        </div>

        <EditorPanel controller={controller} />
      </section>
    </main>
  );
}
