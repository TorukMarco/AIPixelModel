"use client";

import { useRef, useState, type FormEvent } from "react";

import { usePixelEditor } from "@/hooks/usePixelEditor";
import { needsApiKey } from "@/lib/appConfig";
import { resolveApiKey } from "@/lib/sessionKey";
import { generatePixelArt, modifyPixelArt, PixelForgeApiError } from "@/services/api";
import type { AppConfig, Resolution } from "@/types";

export const ZOOM_FOR_SIZE: Record<Resolution, number> = { 16: 16, 32: 8, 64: 4 };

/** One shared engine for both Local Studio and Demo Studio. */
export function usePixelForge(config: AppConfig | null) {
  const [apiKey, setApiKey] = useState("");
  const sessionKeyRef = useRef<string | null>(null);
  const [hasKey, setHasKey] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [size, setSize] = useState<Resolution>(32);
  const [image, setImage] = useState<Awaited<ReturnType<typeof generatePixelArt>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [patchPrompt, setPatchPrompt] = useState("");
  const [isPatching, setIsPatching] = useState(false);
  const [previousImage, setPreviousImage] = useState<
    Awaited<ReturnType<typeof generatePixelArt>> | null
  >(null);
  const [zoom, setZoom] = useState(8);
  const [grid, setGrid] = useState(true);

  const editor = usePixelEditor(image);
  const askForKey = needsApiKey(config);
  const busy = isGenerating || isPatching;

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
    setApiKey("");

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

  function restorePrevious() {
    if (!previousImage) return;
    setImage(previousImage);
    setPreviousImage(null);
    setError(null);
  }

  /** Load a locally composed image (pattern library) into the canvas. */
  function loadExternalImage(result: Awaited<ReturnType<typeof generatePixelArt>>) {
    setImage(result);
    setPreviousImage(null);
    setZoom(ZOOM_FOR_SIZE[result.width as Resolution] ?? 8);
    setError(null);
  }

  return {
    apiKey,
    setApiKey,
    hasKey,
    prompt,
    setPrompt,
    size,
    setSize,
    image,
    error,
    setError,
    remaining,
    setRemaining,
    isGenerating,
    isPatching,
    askForKey,
    busy,
    patchPrompt,
    setPatchPrompt,
    previousImage,
    zoom,
    setZoom,
    grid,
    setGrid,
    editor,
    handleCreate,
    handleModify,
    handlePointer,
    handleDownload,
    restorePrevious,
    loadExternalImage,
  };
}

export type PixelForgeController = ReturnType<typeof usePixelForge>;
