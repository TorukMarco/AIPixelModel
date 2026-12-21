"use client";

import type { EditorTool } from "@/types";

interface EditorToolbarProps {
  tool: EditorTool;
  setTool: (tool: EditorTool) => void;
  color: string;
  setColor: (color: string) => void;
  palette: string[];
  zoom: number;
  setZoom: (zoom: number) => void;
  grid: boolean;
  setGrid: (value: boolean) => void;
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  disabled: boolean;
}

export default function EditorToolbar({
  tool,
  setTool,
  color,
  setColor,
  palette,
  zoom,
  setZoom,
  grid,
  setGrid,
  undo,
  redo,
  canUndo,
  canRedo,
  disabled,
}: EditorToolbarProps) {
  const tools: { id: EditorTool; label: string }[] = [
    { id: "pencil", label: "Lápiz" },
    { id: "eraser", label: "Borrador" },
    { id: "picker", label: "Cuentagotas" },
  ];

  return (
    <div className="editor-toolbar" role="toolbar" aria-label="Herramientas de edición">
      <div className="toolbar-group">
        {tools.map((item) => (
          <button
            key={item.id}
            type="button"
            className={tool === item.id ? "tool-button active" : "tool-button"}
            aria-pressed={tool === item.id}
            disabled={disabled}
            onClick={() => setTool(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="toolbar-group">
        <input
          type="color"
          value={color}
          onChange={(event) => setColor(event.target.value.toUpperCase())}
          aria-label="Color del lápiz"
          disabled={disabled}
        />
        {Array.from(
          new Map(palette.map((item) => [item.toUpperCase(), item.toUpperCase()])).values(),
        )
          .slice(0, 16)
          .map((swatch) => (
          <button
            key={swatch}
            type="button"
            className={color.toUpperCase() === swatch ? "swatch active" : "swatch"}
            style={{ backgroundColor: swatch }}
            aria-label={`Seleccionar color ${swatch}`}
            title={swatch}
            disabled={disabled}
            onClick={() => setColor(swatch)}
          />
        ))}
      </div>

      <div className="toolbar-group">
        <button
          type="button"
          aria-label="Reducir zoom"
          disabled={disabled || zoom <= 1}
          onClick={() => setZoom(Math.max(1, zoom - 1))}
        >
          −
        </button>
        <span className="zoom-label">{zoom}×</span>
        <button
          type="button"
          aria-label="Aumentar zoom"
          disabled={disabled || zoom >= 16}
          onClick={() => setZoom(Math.min(16, zoom + 1))}
        >
          +
        </button>
        <button
          type="button"
          aria-pressed={grid}
          disabled={disabled}
          onClick={() => setGrid(!grid)}
        >
          Cuadrícula
        </button>
      </div>

      <div className="toolbar-group">
        <button type="button" disabled={disabled || !canUndo} onClick={undo}>
          Deshacer
        </button>
        <button type="button" disabled={disabled || !canRedo} onClick={redo}>
          Rehacer
        </button>
      </div>
    </div>
  );
}
