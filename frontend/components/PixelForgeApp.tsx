"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import EditorToolbar from "@/components/EditorToolbar";
import PixelCanvas from "@/components/PixelCanvas";
import { getAppConfig, generatePixelArt, modifyPixelArt, PixelForgeApiError } from "@/services/api";
import type { AppConfig, GeneratedImage, Resolution } from "@/types";
import { usePixelEditor } from "@/hooks/usePixelEditor";
import { needsApiKey, quotaMessage } from "@/lib/appConfig";
import { resolveApiKey } from "@/lib/sessionKey";

const ZOOM_FOR_SIZE: Record<Resolution, number> = { 16: 16, 32: 8, 64: 4 };

export default function PixelForgeApp() {
  const [apiKey, setApiKey] = useState("");
  // Solo memoria de la pestaña: se pierde al cerrar o recargar.
  const sessionKeyRef = useRef<string | null>(null);
  const [hasKey, setHasKey] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [size, setSize] = useState<Resolution>(32);
  const [image, setImage] = useState<GeneratedImage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [configLoading, setConfigLoading] = useState(true);
  const [remaining, setRemaining] = useState<number | null>(null);

  const [patchPrompt, setPatchPrompt] = useState("");
  const [isPatching, setIsPatching] = useState(false);
  const [previousImage, setPreviousImage] = useState<GeneratedImage | null>(null);

  const [zoom, setZoom] = useState(8);
  const [grid, setGrid] = useState(true);
  const editor = usePixelEditor(image);
  const askForKey = needsApiKey(config);
  const busy = isGenerating || isPatching || configLoading;

  useEffect(() => {
    let active = true;
    getAppConfig()
      .then((loaded) => {
        if (!active) return;
        setConfig(loaded);
        setRemaining(loaded.remaining);
        if (loaded.mode === "demo" && !loaded.demo_available) {
          setError(
            "La demo pública no está disponible: falta DEMO_API_KEY en el servidor.",
          );
        } else if (!loaded.model_available) setError(loaded.model_message);
        else if (!loaded.provider_available) {
          setError(
            "El proveedor está temporalmente indisponible por cuota. No se consumirán usos de la demo.",
          );
        }
      })
      .catch(() => {
        if (active) setError("No se pudo cargar la configuración del backend.");
      })
      .finally(() => {
        if (active) setConfigLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isGenerating) return;

    const key = askForKey ? resolveApiKey(apiKey, sessionKeyRef.current) : null;
    const description = prompt.trim();
    if (askForKey && !key) {
      setError("Introduce tu API key de IA.");
      return;
    }
    if (key) {
      sessionKeyRef.current = key;
      setHasKey(true);
    }
    if (!description) {
      setError("Escribe qué quieres crear.");
      return;
    }

    setError(null);
    setIsGenerating(true);
    setApiKey(""); // La clave no permanece visible tras enviarla.

    try {
      const result = await generatePixelArt({ api_key: key, prompt: description, size });
      setImage(result);
      if (result.remaining !== undefined) setRemaining(result.remaining);
      setPreviousImage(null);
      setZoom(ZOOM_FOR_SIZE[size]);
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

  async function handleModify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isPatching || !image) return;

    const key = askForKey ? resolveApiKey(apiKey, sessionKeyRef.current) : null;
    const instruction = patchPrompt.trim();
    if (askForKey && !key) {
      setError("Introduce tu API key de IA para aplicar la modificación.");
      return;
    }
    if (key) {
      sessionKeyRef.current = key;
      setHasKey(true);
    }
    if (!instruction) {
      setError("Describe el cambio que quieres aplicar.");
      return;
    }
    const currentBase64 = editor.getBase64();
    if (!currentBase64) {
      setError("No se pudo leer el estado actual del dibujo.");
      return;
    }

    setError(null);
    setIsPatching(true);
    setApiKey("");

    try {
      const result = await modifyPixelArt({
        api_key: key,
        prompt: instruction,
        drawing: {
          width: image.width,
          height: image.height,
          background: image.background,
          palette: image.palette,
          commands: image.commands,
        },
        image_base64: currentBase64,
        manual_edits: editor.manualEdits,
        size: image.width as Resolution,
      });
      if (result.remaining !== undefined) setRemaining(result.remaining);

      setPreviousImage({ ...image, image_base64: currentBase64 });
      setImage({
        ...image,
        width: result.width,
        height: result.height,
        commands: [...image.commands, ...result.applied_commands],
        image_base64: result.image_base64,
        filename: result.filename,
      });
      setPatchPrompt("");
    } catch (caught) {
      setError(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? caught.message
          : "Ocurrió un error inesperado al aplicar el cambio.",
      );
    } finally {
      setIsPatching(false);
    }
  }

  function handlePointer(x: number, y: number) {
    if (!image) return;
    if (editor.tool === "picker") editor.pickAt(x, y);
    else editor.applyAt(x, y);
  }

  function handleDownload() {
    if (!image) return;
    const base64 = editor.getBase64();
    if (!base64) return;
    const link = document.createElement("a");
    link.href = `data:image/png;base64,${base64}`;
    link.download = image.filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  return (
    <main className="page">
      <section className="app-card" aria-labelledby="app-title">
        <header className="app-header">
          <h1 id="app-title">Pixel Forge AI</h1>
          <p>Crea y edita pixel art ambiental con tu IA (antes AIPixelModel).</p>
        </header>

        <form className="controls" onSubmit={handleCreate}>
          {askForKey && (
            <div className="field">
              <label htmlFor="api-key">API key de tu IA</label>
              <input
                id="api-key"
                type="password"
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                placeholder={hasKey ? "Clave cargada en esta sesión" : "Pega aquí tu API key"}
                autoComplete="off"
                spellCheck={false}
                disabled={busy}
              />
              {hasKey && (
                <p className="key-status">
                  Clave cargada solo en esta sesión. Se olvida al cerrar o recargar.
                  Escribe otra clave para reemplazarla.
                </p>
              )}
            </div>
          )}

          <p className="key-status" role="status">
            {quotaMessage(config, remaining)}
          </p>

          <div className="field">
            <label htmlFor="prompt">¿Qué quieres crear?</label>
            <textarea
              id="prompt"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="Árbol antiguo de fantasía, roca con cristales, pozo de piedra…"
              rows={4}
              maxLength={1000}
              disabled={busy}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="size">Resolución</label>
            <select
              id="size"
              value={size}
              onChange={(event) => setSize(Number(event.target.value) as Resolution)}
              disabled={busy}
            >
              <option value={16}>16 × 16</option>
              <option value={32}>32 × 32</option>
              <option value={64}>64 × 64</option>
            </select>
          </div>

          <button className="primary-button" type="submit" disabled={busy}>
            {configLoading ? "Cargando…" : isGenerating ? "Generando…" : "Crear"}
          </button>

          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
        </form>

        <div className="preview">
          <EditorToolbar
            tool={editor.tool}
            setTool={editor.setTool}
            color={editor.color}
            setColor={editor.setColor}
            palette={image?.palette ?? []}
            zoom={zoom}
            setZoom={setZoom}
            grid={grid}
            setGrid={setGrid}
            undo={editor.undo}
            redo={editor.redo}
            canUndo={(editor.state?.past.length ?? 0) > 0}
            canRedo={(editor.state?.future.length ?? 0) > 0}
            disabled={!image || busy}
          />

          <div className="canvas-frame">
            <PixelCanvas
              image={image}
              canvasRef={editor.canvasRef}
              zoom={zoom}
              grid={grid}
              onPointer={handlePointer}
            />
          </div>

          <form className="patch-form" onSubmit={handleModify}>
            <label htmlFor="patch-prompt">Modificar con IA</label>
            <textarea
              id="patch-prompt"
              value={patchPrompt}
              onChange={(event) => setPatchPrompt(event.target.value)}
              placeholder="Oscurece la parte inferior, añade raíces, cambia a tonos otoñales…"
              rows={2}
              maxLength={500}
              disabled={!image || busy}
            />
            <button
              className="secondary-button"
              type="submit"
              disabled={!image || busy}
            >
              {isPatching ? "Aplicando…" : "Aplicar cambio"}
            </button>
          </form>

          {previousImage && (
            <button
              className="secondary-button"
              type="button"
              onClick={() => {
                setImage(previousImage);
                setPreviousImage(null);
                setError(null);
              }}
            >
              Recuperar estado anterior
            </button>
          )}

          <button
            className="secondary-button"
            type="button"
            onClick={handleDownload}
            disabled={!image || busy}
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
