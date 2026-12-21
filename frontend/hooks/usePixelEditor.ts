"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  applyAiPatch,
  applyTool,
  cloneEditorState,
  createEditorState,
  pickColor,
  redo as redoState,
  undo as undoState,
  type EditorState,
} from "@/lib/pixelEditor";
import type { EditorTool, GeneratedImage } from "@/types";

export type ImageTransition =
  | { kind: "create"; seq: number }
  | { kind: "patch"; seq: number; appliedCommands: Record<string, unknown>[] }
  | { kind: "revert"; seq: number; snapshot: EditorState };

export function usePixelEditor(
  image: GeneratedImage | null,
  transition?: ImageTransition,
) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const handledSeqRef = useRef<number>(-1);
  const [state, setState] = useState<EditorState | null>(null);
  const [tool, setTool] = useState<EditorTool>("pencil");
  const [color, setColor] = useState("#7C6CF5");

  const paint = useCallback((next: EditorState) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = next.width;
    canvas.height = next.height;
    const context = canvas.getContext("2d");
    if (!context) return;
    context.putImageData(
      new ImageData(new Uint8ClampedArray(next.pixels), next.width, next.height),
      0,
      0,
    );
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!image || !canvas) return;

    if (transition?.kind === "revert") {
      if (handledSeqRef.current === transition.seq) return;
      handledSeqRef.current = transition.seq;
      const restored = cloneEditorState(transition.snapshot);
      setState(restored);
      paint(restored);
      return;
    }

    let cancelled = false;
    const bitmap = new window.Image();
    bitmap.onload = () => {
      if (cancelled) return;
      canvas.width = image.width;
      canvas.height = image.height;
      const context = canvas.getContext("2d");
      if (!context) return;
      context.imageSmoothingEnabled = false;
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.drawImage(bitmap, 0, 0, image.width, image.height);
      const pixels = new Uint8ClampedArray(
        context.getImageData(0, 0, canvas.width, canvas.height).data,
      );

      if (transition?.kind === "patch") {
        if (handledSeqRef.current === transition.seq) return;
        handledSeqRef.current = transition.seq;
        setState((previous) => {
          const next =
            previous &&
            previous.width === canvas.width &&
            previous.height === canvas.height
              ? applyAiPatch(previous, pixels, transition.appliedCommands)
              : createEditorState(canvas.width, canvas.height, pixels);
          paint(next);
          return next;
        });
        return;
      }

      if (transition) {
        handledSeqRef.current = transition.seq;
      }
      const next = createEditorState(canvas.width, canvas.height, pixels);
      setState(next);
      paint(next);
    };
    bitmap.src = `data:image/png;base64,${image.image_base64}`;

    return () => {
      cancelled = true;
      bitmap.onload = null;
    };
  }, [image, transition, paint]);

  const applyAt = useCallback(
    (x: number, y: number) => {
      setState((previous) => {
        if (!previous) return previous;
        const next = applyTool(previous, x, y, tool, color);
        paint(next);
        return next;
      });
    },
    [tool, color, paint],
  );

  const pickAt = useCallback(
    (x: number, y: number) => {
      if (!state) return;
      const picked = pickColor(state, x, y);
      if (picked) setColor(picked);
    },
    [state],
  );

  const undo = useCallback(() => {
    setState((previous) => {
      if (!previous) return previous;
      const next = undoState(previous);
      paint(next);
      return next;
    });
  }, [paint]);

  const redo = useCallback(() => {
    setState((previous) => {
      if (!previous) return previous;
      const next = redoState(previous);
      paint(next);
      return next;
    });
  }, [paint]);

  const getBase64 = useCallback(() => {
    const dataUrl = canvasRef.current?.toDataURL("image/png");
    return dataUrl ? dataUrl.split(",")[1] ?? null : null;
  }, []);

  const snapshotState = useCallback(() => {
    return state ? cloneEditorState(state) : null;
  }, [state]);

  return {
    canvasRef,
    state,
    tool,
    setTool,
    color,
    setColor,
    applyAt,
    pickAt,
    undo,
    redo,
    getBase64,
    snapshotState,
    manualEdits: state?.manualEdits ?? [],
  };
}
