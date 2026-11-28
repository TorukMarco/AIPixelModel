"use client";

import { useState, type FormEvent } from "react";

import PixelCanvas from "@/components/PixelCanvas";
import { generatePixelArt, PixelForgeApiError } from "@/services/api";
import type { GeneratedImage } from "@/types";

export default function PixelForgeApp() {
  const [apiKey, setApiKey] = useState("");
  const [prompt, setPrompt] = useState("");
  const [image, setImage] = useState<GeneratedImage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isGenerating) return;

    const key = apiKey.trim();
    const description = prompt.trim();
    if (!key) {
      setError("Introduce tu API key de IA.");
      return;
    }
    if (!description) {
      setError("Escribe qué quieres crear.");
      return;
    }

    setError(null);
    setIsGenerating(true);
    setApiKey(""); // La clave no permanece visible tras enviarla.

    try {
      const result = await generatePixelArt({ api_key: key, prompt: description });
      setImage(result);
    } catch (caught) {
      setError(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? caught.message
          : "Ocurrió un error inesperado al generar el dibujo.",
      );
    } finally {
      setIsGenerating(false);
    }
  }

  function handleDownload() {
    if (!image) return;
    const link = document.createElement("a");
    link.href = `data:image/png;base64,${image.image_base64}`;
    link.download = image.filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  return (
    <main className="page">
      <section className="app-card" aria-labelledby="app-title">
        <header className="app-header">
          <h1 id="app-title">AIPixelModel</h1>
          <p>Crea pixel art con tu IA y descárgalo como PNG.</p>
        </header>

        <form className="controls" onSubmit={handleCreate}>
          <div className="field">
            <label htmlFor="api-key">API key de tu IA</label>
            <input
              id="api-key"
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="Pega aquí tu API key"
              autoComplete="off"
              spellCheck={false}
              disabled={isGenerating}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="prompt">¿Qué quieres crear?</label>
            <textarea
              id="prompt"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="Describe el dibujo que quieres generar…"
              rows={5}
              maxLength={1000}
              disabled={isGenerating}
              required
            />
          </div>

          <button className="primary-button" type="submit" disabled={isGenerating}>
            {isGenerating ? "Generando…" : "Crear"}
          </button>

          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
        </form>

        <div className="preview">
          <div className="canvas-frame">
            <PixelCanvas image={image} />
          </div>
          <button
            className="secondary-button"
            type="button"
            onClick={handleDownload}
            disabled={!image || isGenerating}
          >
            Descargar PNG
          </button>
          {image && (
            <p className="resolution">
              Resolución: {image.width} × {image.height} píxeles
            </p>
          )}
        </div>
      </section>
    </main>
  );
}
