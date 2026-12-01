import { describe, expect, it } from "vitest";

import {
  applyTool,
  createEditorState,
  hexToRgba,
  pickColor,
  pixelAt,
  redo,
  undo,
  withPatchContext,
} from "../lib/pixelEditor";

function blank(width = 4, height = 4) {
  return createEditorState(width, height, new Uint8ClampedArray(width * height * 4));
}

describe("pixel editor", () => {
  it("paints a real RGBA pixel and records the manual edit", () => {
    const state = applyTool(blank(), 1, 2, "pencil", "#FF0000");
    expect(pixelAt(state, 1, 2)).toEqual([255, 0, 0, 255]);
    expect(state.manualEdits).toHaveLength(1);
    expect(state.manualEdits[0].tool).toBe("pencil");
  });

  it("erases a pixel back to transparency", () => {
    const painted = applyTool(blank(), 0, 0, "pencil", "#00FF00");
    const erased = applyTool(painted, 0, 0, "eraser", "#00FF00");
    expect(pixelAt(erased, 0, 0)).toEqual([0, 0, 0, 0]);
  });

  it("picks the color under the cursor", () => {
    const painted = applyTool(blank(), 2, 1, "pencil", "#336699");
    expect(pickColor(painted, 2, 1)).toBe("#336699");
    expect(pickColor(painted, 0, 0)).toBeNull();
  });

  it("undoes and redoes without changing logical dimensions", () => {
    const painted = applyTool(blank(), 3, 3, "pencil", "#FFFFFF");
    const undone = undo(painted);
    expect(pixelAt(undone, 3, 3)).toEqual([0, 0, 0, 0]);
    expect(undone.width).toBe(4);
    expect(undone.height).toBe(4);

    const redone = redo(undone);
    expect(pixelAt(redone, 3, 3)).toEqual([255, 255, 255, 255]);
  });

  it("ignores out-of-bounds edits", () => {
    const state = blank();
    expect(applyTool(state, 9, 9, "pencil", "#FFFFFF")).toBe(state);
  });

  it("edits the last pixel (w-1,h-1) in a 64x64 canvas and no neighbor", () => {
    const size = 64;
    const state = createEditorState(size, size, new Uint8ClampedArray(size * size * 4));
    const painted = applyTool(state, size - 1, size - 1, "pencil", "#123456");
    expect(pixelAt(painted, size - 1, size - 1)).toEqual([0x12, 0x34, 0x56, 255]);
    expect(pixelAt(painted, size - 2, size - 1)).toEqual([0, 0, 0, 0]);
    expect(pixelAt(painted, size - 1, size - 2)).toEqual([0, 0, 0, 0]);
    expect(painted.pixels.length).toBe(size * size * 4);
    expect(pixelAt(painted, size, size - 1)).toBeNull();
    expect(pixelAt(painted, size - 1, size)).toBeNull();
  });

  it("undo restores exactly and redo re-applies on a 64x64 canvas", () => {
    const size = 64;
    const state = createEditorState(size, size, new Uint8ClampedArray(size * size * 4));
    const painted = applyTool(state, 63, 63, "pencil", "#FFFFFF");
    const undone = undo(painted);
    expect(undone.pixels).toEqual(state.pixels);
    const redone = redo(undone);
    expect(redone.pixels).toEqual(painted.pixels);
  });

  it("parses colors and keeps manual edits after an AI patch", () => {
    expect(hexToRgba("#AABBCC")).toEqual([170, 187, 204, 255]);
    const painted = applyTool(blank(), 1, 1, "pencil", "#FF0000");
    const context = withPatchContext(painted.manualEdits, [
      { type: "pixel", x: 2, y: 2 },
    ]);
    expect(context).toHaveLength(2);
    expect(context[0].tool).toBe("pencil");
    expect(context[1].tool).toBe("ai_patch");
  });
});
