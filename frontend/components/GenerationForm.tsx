"use client";

import type { PixelForgeController } from "@/hooks/usePixelForge";
import type { Resolution } from "@/types";

/** Prompt + resolution + generate button, shared by both studios. */
export default function GenerationForm({
  controller,
  loading = false,
}: {
  controller: PixelForgeController;
  loading?: boolean;
}) {
  const { prompt, setPrompt, size, setSize, busy, isGenerating, error, handleCreate } =
    controller;

  return (
    <form className="controls" onSubmit={handleCreate}>
      <div className="field">
        <label htmlFor="prompt">¿Qué quieres crear?</label>
        <textarea
          id="prompt"
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          placeholder="Árbol antiguo de fantasía, roca con cristales, pozo de piedra…"
          rows={4}
          maxLength={1000}
          disabled={busy || loading}
          required
        />
      </div>

      <div className="field">
        <label htmlFor="size">Resolución</label>
        <select
          id="size"
          value={size}
          onChange={(event) => setSize(Number(event.target.value) as Resolution)}
          disabled={busy || loading}
        >
          <option value={16}>16 × 16</option>
          <option value={32}>32 × 32</option>
          <option value={64}>64 × 64</option>
        </select>
      </div>

      <button className="primary-button" type="submit" disabled={busy || loading}>
        {loading ? "Cargando…" : isGenerating ? "Generando…" : "Crear"}
      </button>

      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
