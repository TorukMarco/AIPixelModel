"use client";

import { useRef, useState, type FormEvent } from "react";

import EditorToolbar from "@/components/EditorToolbar";
import LearningPanel from "@/components/LearningPanel";
import LibraryPanel from "@/components/LibraryPanel";
import PixelCanvas from "@/components/PixelCanvas";
import { generatePixelArt, modifyPixelArt, PixelForgeApiError } from "@/services/api";
import type { GeneratedImage, Resolution } from "@/types";
import { usePixelEditor, type ImageTransition } from "@/hooks/usePixelEditor";
import { cloneEditorState, type EditorState } from "@/lib/pixelEditor";
import { resolveSessionApiKey, shouldClearSessionKey } from "@/lib/sessionKey";

const ZOOM_FOR_SIZE: Record<Resolution, number> = { 16: 16, 32: 8, 64: 4 };
const MAX_DRAW_COMMANDS = 512;

interface PreviousCanvasState {
  image: GeneratedImage;
  editorSnapshot: EditorState | null;
}

export default function PixelForgeApp() {
  const [apiKey, setApiKey] = useState("");
  const [sessionKey, setSessionKey] = useState("");
  const [prompt, setPrompt] = useState("");
  const [size, setSize] = useState<Resolution>(32);
  const [image, setImage] = useState<GeneratedImage | null>(null);
  const [transition, setTransition] = useState<ImageTransition>({ kind: "create", seq: 0 });
  const transitionSeq = useRef(0);
  const [error, setError] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);

  const [patchPrompt, setPatchPrompt] = useState("");
  const [isPatching, setIsPatching] = useState(false);
  const [previousState, setPreviousState] = useState<PreviousCanvasState | null>(null);

  const [zoom, setZoom] = useState(8);
  const [grid, setGrid] = useState(true);
  const [libraryToken, setLibraryToken] = useState(0);
  const editor = usePixelEditor(image, transition);

  /** Load a locally composed image (from-text) into the canvas, like "Crear". */
  function applyExternalImage(result: GeneratedImage) {
    transitionSeq.current += 1;
    setTransition({ kind: "create", seq: transitionSeq.current });
    setImage(result);
    setPreviousState(null);
    setZoom(ZOOM_FOR_SIZE[result.width as Resolution] ?? 8);
    setError(null);
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isGenerating) return;

    const key = resolveSessionApiKey(apiKey, sessionKey);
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
    setSessionKey(key);
    setApiKey(""); // La clave no permanece visible tras enviarla; solo vive en memoria.

    try {
      const result = await generatePixelArt({
        api_key: key,
        prompt: description,
        size,
      });
      transitionSeq.current += 1;
      setTransition({ kind: "create", seq: transitionSeq.current });
      setImage(result);
      setPreviousState(null);
      setZoom(ZOOM_FOR_SIZE[size]);
    } catch (caught) {
      if (caught instanceof PixelForgeApiError && shouldClearSessionKey(caught.code)) {
        setSessionKey("");
      }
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

    const key = resolveSessionApiKey(apiKey, sessionKey);
    const instruction = patchPrompt.trim();
    if (!key) {
      setError("Introduce tu API key de IA para aplicar la modificación.");
      return;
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

    const prePatchSnapshot = editor.snapshotState();
    setError(null);
    setIsPatching(true);
    setSessionKey(key);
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

      transitionSeq.current += 1;
      setPreviousState({
        image: { ...image, image_base64: currentBase64 },
        editorSnapshot: prePatchSnapshot,
      });
      setTransition({
        kind: "patch",
        seq: transitionSeq.current,
        appliedCommands: result.applied_commands,
      });
      setImage({
        ...image,
        width: result.width,
        height: result.height,
        palette: result.palette ?? image.palette,
        commands: [...image.commands, ...result.applied_commands].slice(-MAX_DRAW_COMMANDS),
        image_base64: result.image_base64,
        filename: result.filename,
      });
      setPatchPrompt("");
    } catch (caught) {
      if (caught instanceof PixelForgeApiError && shouldClearSessionKey(caught.code)) {
        setSessionKey("");
      }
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
          <p>Crea y edita pixel art ambiental con tu IA.</p>
        </header>

        <form className="controls" onSubmit={handleCreate}>
          <div className="field">
            <label htmlFor="api-key">API key de tu IA</label>
            <input
              id="api-key"
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder={
                sessionKey
                  ? "Clave activa en memoria (pega otra para cambiarla)"
                  : "Pega aquí tu API key (Gemini, OpenAI, OpenRouter, Groq, Anthropic)"
              }
              autoComplete="off"
              spellCheck={false}
              disabled={isGenerating || isPatching}
              required={!sessionKey}
            />
            {sessionKey && (
              <div className="session-key-status">
                <span>Clave activa solo en memoria para esta sesión</span>
                <button
                  type="button"
                  className="link-button"
                  disabled={isGenerating || isPatching}
                  onClick={() => {
                    setSessionKey("");
                    setApiKey("");
                  }}
                >
                  Olvidar clave
                </button>
              </div>
            )}
          </div>

          <div className="field">
            <label htmlFor="prompt">¿Qué quieres crear?</label>
            <textarea
              id="prompt"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="Árbol antiguo de fantasía, roca con cristales, pozo de piedra…"
              rows={4}
              maxLength={1000}
              disabled={isGenerating || isPatching}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="size">Resolución</label>
            <select
              id="size"
              value={size}
              onChange={(event) => setSize(Number(event.target.value) as Resolution)}
              disabled={isGenerating || isPatching}
            >
              <option value={16}>16 × 16</option>
              <option value={32}>32 × 32</option>
              <option value={64}>64 × 64</option>
            </select>
          </div>

          <button className="primary-button" type="submit" disabled={isGenerating || isPatching}>
            {isGenerating ? "Generando…" : "Crear"}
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
            disabled={!image || isGenerating || isPatching}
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
              disabled={!image || isGenerating || isPatching}
            />
            <button
              className="secondary-button"
              type="submit"
              disabled={!image || isGenerating || isPatching}
            >
              {isPatching ? "Aplicando…" : "Aplicar cambio"}
            </button>
          </form>

          {previousState && (
            <button
              className="secondary-button"
              type="button"
              onClick={() => {
                transitionSeq.current += 1;
                if (previousState.editorSnapshot) {
                  setTransition({
                    kind: "revert",
                    seq: transitionSeq.current,
                    snapshot: cloneEditorState(previousState.editorSnapshot),
                  });
                } else {
                  setTransition({ kind: "create", seq: transitionSeq.current });
                }
                setImage(previousState.image);
                setPreviousState(null);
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
            disabled={!image || isGenerating || isPatching}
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

      <div className="side-panels">
        <LibraryPanel
          currentImage={image}
          promptSuggestion={prompt}
          refreshToken={libraryToken}
          onImageLoaded={applyExternalImage}
        />
        <LearningPanel
          currentImage={image}
          promptSuggestion={prompt}
          onLibraryChanged={() => setLibraryToken((token) => token + 1)}
        />
      </div>
    </main>
  );
}
