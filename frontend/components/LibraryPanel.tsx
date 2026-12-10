"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  composeFromText,
  composePatterns,
  deletePattern,
  listPatterns,
  PixelForgeApiError,
  ratePattern,
  savePattern,
  verifyApiKey,
} from "@/services/api";
import {
  PATTERN_CATEGORIES,
  describeEventStatus,
  isValidPatternId,
  parseTagList,
  previewSize,
  suggestionFromPrompt,
} from "@/lib/library";
import type {
  GeneratedImage,
  Pattern,
  PatternCategory,
  Resolution,
} from "@/types";

interface LibraryPanelProps {
  currentImage: GeneratedImage | null;
  promptSuggestion: string;
  refreshToken: number;
  onImageLoaded: (image: GeneratedImage) => void;
}

function messageIsError(text: string): boolean {
  return text.startsWith("Error:");
}

export default function LibraryPanel({
  currentImage,
  promptSuggestion,
  refreshToken,
  onImageLoaded,
}: LibraryPanelProps) {
  const [visible, setVisible] = useState(false);
  const [patterns, setPatterns] = useState<Pattern[]>([]);
  const [previews, setPreviews] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<PatternCategory | "">("");
  const [resolution, setResolution] = useState<Resolution | "">("");

  const [fromText, setFromText] = useState("");
  const [fromTextSize, setFromTextSize] = useState<Resolution>(32);
  const [isComposing, setIsComposing] = useState(false);

  const [newId, setNewId] = useState("");
  const [newCategory, setNewCategory] = useState<PatternCategory>("object");
  const [newTags, setNewTags] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  const [verifyKey, setVerifyKey] = useState("");
  const [isVerifying, setIsVerifying] = useState(false);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      const list = await listPatterns({ query, category, resolution, limit: 20 });
      setPatterns(list);
      const entries = await Promise.all(
        list.map(async (pattern) => {
          try {
            const composed = await composePatterns(
              [{ id: pattern.id }],
              previewSize(pattern),
            );
            return [pattern.id, composed.image_base64] as const;
          } catch {
            return [pattern.id, null] as const;
          }
        }),
      );
      const map: Record<string, string> = {};
      for (const [id, png] of entries) {
        if (png !== null) map[id] = png;
      }
      setPreviews(map);
      setMessage(null);
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo cargar la biblioteca.",
      );
    } finally {
      setIsLoading(false);
    }
  }, [query, category, resolution]);

  useEffect(() => {
    if (!visible) return;
    void refresh();
  }, [visible, refreshToken, refresh]);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await refresh();
  }

  async function handleFromText(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const prompt = fromText.trim();
    if (!prompt || isComposing) return;
    setIsComposing(true);
    setMessage(null);
    try {
      const result = await composeFromText({ prompt, size: fromTextSize });
      onImageLoaded(result);
      setMessage(`Composición local creada desde "${prompt}".`);
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo componer desde la biblioteca.",
      );
    } finally {
      setIsComposing(false);
    }
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!currentImage || isSaving) return;
    const id = newId.trim();
    if (!isValidPatternId(id)) {
      setMessage(
        "Error: el id debe ser minúsculas, números, guiones o guiones bajos (empezando por letra o número).",
      );
      return;
    }
    const tags = parseTagList(newTags);
    if (tags.length === 0) {
      setMessage("Error: añade al menos una etiqueta.");
      return;
    }
    setIsSaving(true);
    setMessage(null);
    try {
      await savePattern({
        id,
        category: newCategory,
        resolutions: [currentImage.width as Resolution],
        palette: currentImage.palette,
        structure: {
          size: currentImage.width as Resolution,
          commands: currentImage.commands,
        },
        tags,
        version: 1,
        origin: "manual",
        quality_estimated: 0,
      });
      setNewId("");
      setNewTags("");
      setMessage(`Patrón "${id}" guardado en la biblioteca.`);
      await refresh();
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo guardar el patrón.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  async function handleRate(pattern: Pattern, status: "accepted" | "rejected") {
    setMessage(null);
    try {
      await ratePattern(pattern.id, status);
      setMessage(
        `Patrón "${pattern.id}" ${describeEventStatus(status).toLowerCase()}.` +
          (status === "rejected"
            ? " Su copia se conserva en el historial y se puede reimportar."
            : ""),
      );
      await refresh();
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo registrar la valoración.",
      );
    }
  }

  async function handleDelete(pattern: Pattern) {
    setMessage(null);
    try {
      await deletePattern(pattern.id);
      setMessage(`Patrón "${pattern.id}" eliminado.`);
      await refresh();
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo borrar el patrón.",
      );
    }
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = verifyKey.trim();
    if (!key || isVerifying) return;
    setIsVerifying(true);
    setMessage(null);
    try {
      const result = await verifyApiKey({ api_key: key });
      setMessage(
        `${result.valid ? "Clave válida" : "Clave no válida"} — ${result.provider}${
          result.model ? ` / ${result.model}` : ""
        }: ${result.message}`,
      );
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo verificar la API key.",
      );
    } finally {
      setIsVerifying(false);
    }
  }

  return (
    // Uncontrolled on purpose: React must not fight the native open toggle.
    <details
      className="panel"
      onToggle={(event) => setVisible(event.currentTarget.open)}
    >
      <summary>Biblioteca de patrones</summary>

      <div className="panel-body">
        <form className="panel-row" onSubmit={handleSearch}>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Buscar por texto…"
            aria-label="Buscar patrones"
          />
          <select
            value={category}
            onChange={(event) =>
              setCategory(event.target.value as PatternCategory | "")
            }
            aria-label="Filtrar por categoría"
          >
            <option value="">Todas las categorías</option>
            {PATTERN_CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
          <select
            value={resolution}
            onChange={(event) =>
              setResolution(Number(event.target.value) as Resolution | "")
            }
            aria-label="Filtrar por resolución"
          >
            <option value="">Cualquier resolución</option>
            <option value={16}>16 × 16</option>
            <option value={32}>32 × 32</option>
            <option value={64}>64 × 64</option>
          </select>
          <button className="secondary-button" type="submit" disabled={isLoading}>
            {isLoading ? "Cargando…" : "Buscar"}
          </button>
        </form>

        <ul className="pattern-list">
          {patterns.map((pattern) => (
            <li key={pattern.id} className="pattern-card">
              <div className="pattern-preview">
                {previews[pattern.id] ? (
                  // eslint-disable-next-line @next/next/no-img-element -- tiny pixel-art PNG from the local backend
                  <img
                    src={`data:image/png;base64,${previews[pattern.id]}`}
                    alt={`Vista previa de ${pattern.id}`}
                    width={48}
                    height={48}
                  />
                ) : (
                  <span className="pattern-preview-empty">—</span>
                )}
              </div>
              <div className="pattern-info">
                <strong>{pattern.id}</strong>
                <span className="pattern-meta">
                  {pattern.category} · {pattern.resolutions.join("/")} ·{" "}
                  {pattern.origin} · calidad {pattern.quality_estimated}
                </span>
                <span className="pattern-tags">{pattern.tags.join(", ")}</span>
              </div>
              <div className="pattern-actions">
                <button
                  type="button"
                  className="link-button"
                  onClick={() => void handleRate(pattern, "accepted")}
                >
                  Aceptar
                </button>
                <button
                  type="button"
                  className="link-button"
                  onClick={() => void handleRate(pattern, "rejected")}
                >
                  Rechazar
                </button>
                <button
                  type="button"
                  className="link-button"
                  onClick={() => void handleDelete(pattern)}
                >
                  Borrar
                </button>
              </div>
            </li>
          ))}
          {!isLoading && patterns.length === 0 && (
            <li className="pattern-empty">
              La biblioteca está vacía. Guarda el dibujo actual o compone desde
              texto.
            </li>
          )}
        </ul>

        <form className="panel-form" onSubmit={handleFromText}>
          <label htmlFor="from-text">Componer desde texto (sin IA)</label>
          <div className="panel-row">
            <input
              id="from-text"
              type="text"
              value={fromText}
              onChange={(event) => setFromText(event.target.value)}
              placeholder="bosque, roca, árbol…"
              maxLength={1000}
            />
            <select
              value={fromTextSize}
              onChange={(event) =>
                setFromTextSize(Number(event.target.value) as Resolution)
              }
              aria-label="Resolución de la composición"
            >
              <option value={16}>16 × 16</option>
              <option value={32}>32 × 32</option>
              <option value={64}>64 × 64</option>
            </select>
            <button
              className="secondary-button"
              type="submit"
              disabled={isComposing || !fromText.trim()}
            >
              {isComposing ? "Componiendo…" : "Componer"}
            </button>
          </div>
        </form>

        <form className="panel-form" onSubmit={handleSave}>
          <label htmlFor="pattern-id">Guardar el dibujo actual como patrón</label>
          <div className="panel-row">
            <input
              id="pattern-id"
              type="text"
              value={newId}
              onChange={(event) => setNewId(event.target.value)}
              placeholder={
                promptSuggestion.trim()
                  ? suggestionFromPrompt(promptSuggestion)
                  : "mi-patron"
              }
              maxLength={64}
              disabled={!currentImage}
            />
            <select
              value={newCategory}
              onChange={(event) =>
                setNewCategory(event.target.value as PatternCategory)
              }
              disabled={!currentImage}
              aria-label="Categoría del patrón"
            >
              {PATTERN_CATEGORIES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          <div className="panel-row">
            <input
              type="text"
              value={newTags}
              onChange={(event) => setNewTags(event.target.value)}
              placeholder="etiquetas separadas por comas"
              disabled={!currentImage}
            />
            <button
              className="secondary-button"
              type="submit"
              disabled={!currentImage || isSaving}
            >
              {isSaving ? "Guardando…" : "Guardar patrón"}
            </button>
          </div>
        </form>

        <form className="panel-form" onSubmit={handleVerify}>
          <label htmlFor="verify-key">Verificar API key (petición de texto)</label>
          <div className="panel-row">
            <input
              id="verify-key"
              type="password"
              value={verifyKey}
              onChange={(event) => setVerifyKey(event.target.value)}
              placeholder="Pega la clave a verificar"
              autoComplete="off"
              spellCheck={false}
            />
            <button
              className="secondary-button"
              type="submit"
              disabled={isVerifying || !verifyKey.trim()}
            >
              {isVerifying ? "Verificando…" : "Verificar"}
            </button>
          </div>
        </form>

        {message && (
          <p
            className={messageIsError(message) ? "panel-message error" : "panel-message ok"}
            role="status"
          >
            {message}
          </p>
        )}
      </div>
    </details>
  );
}
