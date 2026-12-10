"use client";

import { useRef, type PointerEvent, type RefObject } from "react";

import type { GeneratedImage } from "@/types";

interface PixelCanvasProps {
  image: GeneratedImage | null;
  canvasRef: RefObject<HTMLCanvasElement | null>;
  zoom: number;
  grid: boolean;
  onPointer: (x: number, y: number) => void;
}

export default function PixelCanvas({
  image,
  canvasRef,
  zoom,
  grid,
  onPointer,
}: PixelCanvasProps) {
  const drawing = useRef(false);
  const lastPoint = useRef<{ x: number; y: number } | null>(null);

  if (!image) {
    return (
      <div className="canvas-empty" aria-label="Lienzo vacío">
        <span className="canvas-empty-icon" aria-hidden="true">▦</span>
        <p>Aún no hay dibujo.</p>
        <p className="canvas-empty-hint">Describe un recurso y pulsa Crear.</p>
      </div>
    );
  }

  function coordinates(event: PointerEvent<HTMLCanvasElement>) {
    const canvas = event.currentTarget;
    const rect = canvas.getBoundingClientRect();
    const x = Math.floor(((event.clientX - rect.left) / rect.width) * canvas.width);
    const y = Math.floor(((event.clientY - rect.top) / rect.height) * canvas.height);
    return { x, y };
  }

  function handleDown(event: PointerEvent<HTMLCanvasElement>) {
    event.preventDefault();
    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      // Synthetic pointers do not have a capture target; editing still works.
    }
    drawing.current = true;
    const point = coordinates(event);
    lastPoint.current = point;
    onPointer(point.x, point.y);
  }

  function handleMove(event: PointerEvent<HTMLCanvasElement>) {
    if (!drawing.current) return;
    const point = coordinates(event);
    if (
      lastPoint.current &&
      lastPoint.current.x === point.x &&
      lastPoint.current.y === point.y
    ) {
      return;
    }
    lastPoint.current = point;
    onPointer(point.x, point.y);
  }

  function handleUp(event: PointerEvent<HTMLCanvasElement>) {
    drawing.current = false;
    lastPoint.current = null;
    try {
      if (event.currentTarget.hasPointerCapture(event.pointerId)) {
        event.currentTarget.releasePointerCapture(event.pointerId);
      }
    } catch {
      // Ignore synthetic pointer cleanup errors.
    }
  }

  const style = {
    width: `${image.width * zoom}px`,
    height: `${image.height * zoom}px`,
  };

  return (
    <div className="canvas-scroll">
      <div className="canvas-stage" style={style}>
        <canvas
          ref={canvasRef}
          className="pixel-canvas"
          style={style}
          role="img"
          aria-label={`Pixel art editable de ${image.width} por ${image.height} píxeles`}
          onPointerDown={handleDown}
          onPointerMove={handleMove}
          onPointerUp={handleUp}
          onPointerCancel={handleUp}
        />
        {grid && (
          <div
            className="canvas-grid"
            style={{ backgroundSize: `${zoom}px ${zoom}px` }}
            aria-hidden="true"
          />
        )}
      </div>
    </div>
  );
}
