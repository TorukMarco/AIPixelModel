"use client";

import { useEffect, useState } from "react";

import DemoStudio from "@/components/DemoStudio";
import LearningPanel from "@/components/LearningPanel";
import LibraryPanel from "@/components/LibraryPanel";
import LocalStudio from "@/components/LocalStudio";
import { usePixelForge } from "@/hooks/usePixelForge";
import { getAppConfig } from "@/services/api";
import type { AppConfig } from "@/types";

/** Chooses the experience once /api/config resolves; never duplicates the engine. */
export default function PixelForgeApp() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [libraryToken, setLibraryToken] = useState(0);
  const controller = usePixelForge(config);

  useEffect(() => {
    let active = true;
    getAppConfig()
      .then((loaded) => {
        if (!active) return;
        setConfig(loaded);
        controller.setRemaining(loaded.remaining);
        if (loaded.mode === "demo") {
          if (!loaded.demo_available) {
            setNotice(
              "La demo pública no está disponible temporalmente. Vuelve a intentarlo más tarde.",
            );
          } else if (!loaded.provider_available) {
            setNotice(
              "El proveedor está temporalmente indisponible por cuota; no se consumirán usos.",
            );
          }
        } else if (!loaded.model_available) {
          setNotice(loaded.model_message);
        }
      })
      .catch(() => {
        if (active) setNotice("No se pudo cargar la configuración del backend.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // The controller setters are stable for the lifetime of the component.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!config) {
    return (
      <main className="page">
        <section className="app-card" aria-labelledby="app-title">
          <header className="app-header">
            <h1 id="app-title">Pixel Forge AI</h1>
            <p>{notice ?? "Cargando estudio…"}</p>
          </header>
        </section>
      </main>
    );
  }

  return config.mode === "demo" ? (
    <DemoStudio config={config} controller={controller} notice={notice} loading={loading} />
  ) : (
    <LocalStudio controller={controller} notice={notice} loading={loading}>
      <LibraryPanel
        currentImage={controller.image}
        promptSuggestion={controller.prompt}
        refreshToken={libraryToken}
        onImageLoaded={controller.loadExternalImage}
      />
      <LearningPanel
        currentImage={controller.image}
        promptSuggestion={controller.prompt}
        onLibraryChanged={() => setLibraryToken((token) => token + 1)}
      />
    </LocalStudio>
  );
}
