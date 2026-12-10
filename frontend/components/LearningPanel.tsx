"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  extractPattern,
  listLearningEvents,
  PixelForgeApiError,
  savePattern,
} from "@/services/api";
import {
  LEARNING_INPUT_SOURCES,
  LEARNING_SOURCES,
  LEARNING_STATUSES,
  PATTERN_CATEGORIES,
  describeEventSource,
  describeEventStatus,
  eventReimportable,
  formatEventDate,
  isValidPatternId,
  parseTagList,
  suggestionFromPrompt,
} from "@/lib/library";
import type {
  GeneratedImage,
  LearningEvent,
  LearningSource,
  LearningStatus,
  PatternCategory,
} from "@/types";

type ExtractSource = Exclude<LearningSource, "rating">;

interface LearningPanelProps {
  currentImage: GeneratedImage | null;
  promptSuggestion: string;
  onLibraryChanged: () => void;
}

export default function LearningPanel({
  currentImage,
  promptSuggestion,
  onLibraryChanged,
}: LearningPanelProps) {
  const [visible, setVisible] = useState(false);
  const [events, setEvents] = useState<LearningEvent[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const [source, setSource] = useState<LearningSource | "">("");
  const [status, setStatus] = useState<LearningStatus | "">("");

  const [extractId, setExtractId] = useState("");
  const [extractCategory, setExtractCategory] = useState<PatternCategory>("object");
  const [extractTags, setExtractTags] = useState("");
  const [extractSource, setExtractSource] = useState<ExtractSource>("reference");
  const [isExtracting, setIsExtracting] = useState(false);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      const list = await listLearningEvents({ source, status, limit: 50 });
      setEvents(list);
      setMessage(null);
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo cargar el historial.",
      );
    } finally {
      setIsLoading(false);
    }
  }, [source, status]);

  useEffect(() => {
    if (!visible) return;
    void refresh();
  }, [visible, refresh]);

  async function handleExtract(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!currentImage || isExtracting) return;
    const id = extractId.trim();
    if (!isValidPatternId(id)) {
      setMessage(
        "Error: el id debe ser minúsculas, números, guiones o guiones bajos (empezando por letra o número).",
      );
      return;
    }
    const tags = parseTagList(extractTags);
    if (tags.length === 0) {
      setMessage("Error: añade al menos una etiqueta.");
      return;
    }
    setIsExtracting(true);
    setMessage(null);
    try {
      await extractPattern({
        drawing: {
          width: currentImage.width,
          height: currentImage.height,
          background: currentImage.background,
          palette: currentImage.palette,
          commands: currentImage.commands,
        },
        id,
        category: extractCategory,
        tags,
        source: extractSource,
      });
      setExtractId("");
      setExtractTags("");
      setMessage(
        `Patrón "${id}" extraído con estado pendiente. Valídalo desde la biblioteca.`,
      );
      onLibraryChanged();
      await refresh();
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo extraer el patrón.",
      );
    } finally {
      setIsExtracting(false);
    }
  }

  async function handleReimport(event: LearningEvent) {
    if (!event.pattern) return;
    setMessage(null);
    try {
      await savePattern(event.pattern);
      setMessage(`Patrón "${event.pattern.id}" reimportado desde el historial.`);
      onLibraryChanged();
    } catch (caught) {
      setMessage(
        caught instanceof PixelForgeApiError || caught instanceof Error
          ? `Error: ${caught.message}`
          : "Error: no se pudo reimportar el patrón.",
      );
    }
  }

  return (
    // Uncontrolled on purpose: React must not fight the native open toggle.
    <details
      className="panel"
      onToggle={(event) => setVisible(event.currentTarget.open)}
    >
      <summary>Aprendizaje local</summary>

      <div className="panel-body">
        <p className="panel-note">
          Memoria local del proyecto: registra qué se aceptó, rechazó o corrigió.
          No entrena modelos ni usa servicios externos.
        </p>

        <form className="panel-row" onSubmit={(event) => { event.preventDefault(); void refresh(); }}>
          <select
            value={source}
            onChange={(event) => setSource(event.target.value as LearningSource | "")}
            aria-label="Filtrar por origen"
          >
            <option value="">Todos los orígenes</option>
            {LEARNING_SOURCES.map((item) => (
              <option key={item} value={item}>
                {describeEventSource(item)}
              </option>
            ))}
          </select>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as LearningStatus | "")}
            aria-label="Filtrar por estado"
          >
            <option value="">Todos los estados</option>
            {LEARNING_STATUSES.map((item) => (
              <option key={item} value={item}>
                {describeEventStatus(item)}
              </option>
            ))}
          </select>
          <button className="secondary-button" type="submit" disabled={isLoading}>
            {isLoading ? "Cargando…" : "Actualizar"}
          </button>
        </form>

        <ul className="event-list">
          {events.map((event) => (
            <li key={event.id} className="event-item">
              <div className="event-head">
                <span className={`badge badge-${event.status}`}>
                  {describeEventStatus(event.status)}
                </span>
                <span className="event-source">{describeEventSource(event.source)}</span>
                <time dateTime={event.created_at}>{formatEventDate(event.created_at)}</time>
              </div>
              {event.pattern_id && (
                <div className="event-pattern">Patrón: {event.pattern_id}</div>
              )}
              {event.notes && <div className="event-notes">«{event.notes}»</div>}
              {eventReimportable(event) && (
                <button
                  type="button"
                  className="link-button"
                  onClick={() => void handleReimport(event)}
                >
                  Reimportar
                </button>
              )}
            </li>
          ))}
          {!isLoading && events.length === 0 && (
            <li className="pattern-empty">
              Sin eventos todavía. Extrae un patrón del dibujo actual para empezar.
            </li>
          )}
        </ul>

        <form className="panel-form" onSubmit={handleExtract}>
          <label htmlFor="extract-id">Extraer patrón del dibujo actual</label>
          <div className="panel-row">
            <input
              id="extract-id"
              type="text"
              value={extractId}
              onChange={(event) => setExtractId(event.target.value)}
              placeholder={
                promptSuggestion.trim()
                  ? suggestionFromPrompt(promptSuggestion)
                  : "patron-extraido"
              }
              maxLength={64}
              disabled={!currentImage}
            />
            <select
              value={extractCategory}
              onChange={(event) =>
                setExtractCategory(event.target.value as PatternCategory)
              }
              disabled={!currentImage}
              aria-label="Categoría del patrón extraído"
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
              value={extractTags}
              onChange={(event) => setExtractTags(event.target.value)}
              placeholder="etiquetas separadas por comas"
              disabled={!currentImage}
            />
            <select
              value={extractSource}
              onChange={(event) =>
                setExtractSource(event.target.value as ExtractSource)
              }
              disabled={!currentImage}
              aria-label="Origen del evento"
            >
              {LEARNING_INPUT_SOURCES.map((item) => (
                <option key={item} value={item}>
                  {describeEventSource(item)}
                </option>
              ))}
            </select>
            <button
              className="secondary-button"
              type="submit"
              disabled={!currentImage || isExtracting}
            >
              {isExtracting ? "Extrayendo…" : "Extraer"}
            </button>
          </div>
          {!currentImage && (
            <p className="panel-note">Genera un dibujo para poder extraerlo.</p>
          )}
        </form>

        {message && (
          <p
            className={message.startsWith("Error:") ? "panel-message error" : "panel-message ok"}
            role="status"
          >
            {message}
          </p>
        )}
      </div>
    </details>
  );
}
