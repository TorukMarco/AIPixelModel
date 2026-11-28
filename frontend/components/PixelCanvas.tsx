"use client";

import { useEffect, useRef } from "react";

import type { GeneratedImage } from "@/types";

interface PixelCanvasProps {
  image: GeneratedImage | null;
}

export default function PixelCanvas({ image }: PixelCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!image || !canvas) return;

    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext("2d");
    if (!context) return;

    const bitmap = new window.Image();
    bitmap.onload = () => {
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.imageSmoothingEnabled = false;
      context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    };
    bitmap.src = `data:image/png;base64,${image.image_base64}`;
  }, [image]);

  if (!image) {
    return (
      <div className="canvas-empty" aria-label="Lienzo vacío">
        <span className="canvas-empty-icon" aria-hidden="true">▦</span>
        <p>Aún no hay dibujo.</p>
        <p className="canvas-empty-hint">Escribe una descripción y pulsa Crear.</p>
      </div>
    );
  }

  return (
    <canvas
      ref={canvasRef}
      className="pixel-canvas"
      role="img"
      aria-label={`Pixel art de ${image.width} por ${image.height} píxeles`}
    />
  );
}
