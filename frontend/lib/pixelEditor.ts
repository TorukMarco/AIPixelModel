import type { EditorTool, ManualEdit } from "@/types";

export type Rgba = readonly [number, number, number, number];

export interface EditorState {
  width: number;
  height: number;
  pixels: Uint8ClampedArray;
  past: Uint8ClampedArray[];
  future: Uint8ClampedArray[];
  manualEdits: ManualEdit[];
}

export const MAX_HISTORY = 50;
export const MAX_MANUAL_EDITS = 200;

export function hexToRgba(hex: string): Rgba {
  const value = hex.replace("#", "");
  return [
    parseInt(value.slice(0, 2), 16),
    parseInt(value.slice(2, 4), 16),
    parseInt(value.slice(4, 6), 16),
    255,
  ];
}

export function rgbaToHex(r: number, g: number, b: number): string {
  const part = (value: number) => value.toString(16).padStart(2, "0");
  return `#${part(r)}${part(g)}${part(b)}`.toUpperCase();
}

export function createEditorState(
  width: number,
  height: number,
  pixels: Uint8ClampedArray,
): EditorState {
  return {
    width,
    height,
    pixels: new Uint8ClampedArray(pixels),
    past: [],
    future: [],
    manualEdits: [],
  };
}

function inside(state: EditorState, x: number, y: number): boolean {
  return Number.isInteger(x) && Number.isInteger(y) && x >= 0 && y >= 0 && x < state.width && y < state.height;
}

function offset(state: EditorState, x: number, y: number): number {
  return (y * state.width + x) * 4;
}

export function pixelAt(state: EditorState, x: number, y: number): Rgba | null {
  if (!inside(state, x, y)) return null;
  const i = offset(state, x, y);
  return [state.pixels[i], state.pixels[i + 1], state.pixels[i + 2], state.pixels[i + 3]];
}

export function pickColor(state: EditorState, x: number, y: number): string | null {
  const pixel = pixelAt(state, x, y);
  if (!pixel || pixel[3] === 0) return null;
  return rgbaToHex(pixel[0], pixel[1], pixel[2]);
}

export function cloneEditorState(state: EditorState): EditorState {
  return {
    width: state.width,
    height: state.height,
    pixels: new Uint8ClampedArray(state.pixels),
    past: state.past.map((snapshot) => new Uint8ClampedArray(snapshot)),
    future: state.future.map((snapshot) => new Uint8ClampedArray(snapshot)),
    manualEdits: state.manualEdits.map((entry) => ({ ...entry })),
  };
}

/** Apply a tool to a real RGBA pixel, recording undo/redo and manual edits. */
export function applyTool(
  state: EditorState,
  x: number,
  y: number,
  tool: EditorTool,
  color: string,
): EditorState {
  if (!inside(state, x, y)) return state;
  if (tool === "picker") return state;

  const i = offset(state, x, y);
  const [r, g, b, a] = tool === "eraser" ? [0, 0, 0, 0] : hexToRgba(color);
  if (
    state.pixels[i] === r &&
    state.pixels[i + 1] === g &&
    state.pixels[i + 2] === b &&
    state.pixels[i + 3] === a
  ) {
    return state;
  }

  const pixels = new Uint8ClampedArray(state.pixels);
  pixels[i] = r;
  pixels[i + 1] = g;
  pixels[i + 2] = b;
  pixels[i + 3] = a;

  const manualEdits = [
    ...state.manualEdits,
    {
      tool,
      x,
      y,
      color: tool === "eraser" ? undefined : color,
      detail: tool === "eraser" ? `Borrado (${x},${y})` : `Pintado (${x},${y}) ${color}`,
    },
  ].slice(-MAX_MANUAL_EDITS);

  return {
    ...state,
    pixels,
    past: [...state.past, new Uint8ClampedArray(state.pixels)].slice(-MAX_HISTORY),
    future: [],
    manualEdits,
  };
}

export function undo(state: EditorState): EditorState {
  if (state.past.length === 0) return state;
  const previous = state.past[state.past.length - 1];
  return {
    ...state,
    pixels: new Uint8ClampedArray(previous),
    past: state.past.slice(0, -1),
    future: [new Uint8ClampedArray(state.pixels), ...state.future].slice(0, MAX_HISTORY),
  };
}

export function redo(state: EditorState): EditorState {
  if (state.future.length === 0) return state;
  const next = state.future[0];
  return {
    ...state,
    pixels: new Uint8ClampedArray(next),
    past: [...state.past, new Uint8ClampedArray(state.pixels)].slice(-MAX_HISTORY),
    future: state.future.slice(1),
  };
}

/** Keep manual-edit context across an AI patch without altering AI commands. */
export function withPatchContext(
  manualEdits: ManualEdit[],
  appliedCommands: Record<string, unknown>[],
): ManualEdit[] {
  return [
    ...manualEdits,
    {
      tool: "ai_patch" as const,
      detail: `Modificación por IA con ${appliedCommands.length} comandos`,
    },
  ].slice(-MAX_MANUAL_EDITS);
}

/** Apply an AI patch result while preserving undo/redo history and manual edits. */
export function applyAiPatch(
  state: EditorState,
  newPixels: Uint8ClampedArray,
  appliedCommands: Record<string, unknown>[],
): EditorState {
  return {
    ...state,
    pixels: new Uint8ClampedArray(newPixels),
    past: [...state.past, new Uint8ClampedArray(state.pixels)].slice(-MAX_HISTORY),
    future: [],
    manualEdits: withPatchContext(state.manualEdits, appliedCommands),
  };
}
