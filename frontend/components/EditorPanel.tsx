"use client";

import EditorToolbar from "@/components/EditorToolbar";
import PixelCanvas from "@/components/PixelCanvas";
import type { PixelForgeController } from "@/hooks/usePixelForge";

/** Shared canvas, tools, AI patch form and PNG export for both studios. */
export default function EditorPanel({
  controller,
}: {
  controller: PixelForgeController;
}) {
  const {
    image,
    busy,
    patchPrompt,
    setPatchPrompt,
    previousImage,
    zoom,
    setZoom,
    grid,
    setGrid,
    editor,
    handleModify,
    handlePointer,
    handleDownload,
    restorePrevious,
  } = controller;

  return (
    <div className="preview">
      <EditorToolbar
        tool={editor.tool}
        setTool={editor.setTool}
        color={editor.color}
        setColor={editor.setColor}
        palette={image?.palette ?? []}
        zoom={zoom}
        setZoom={setZoom}
        grid={grid}
        setGrid={setGrid}
        undo={editor.undo}
        redo={editor.redo}
        canUndo={(editor.state?.past.length ?? 0) > 0}
        canRedo={(editor.state?.future.length ?? 0) > 0}
        disabled={!image || busy}
      />

      <div className="canvas-frame">
        <PixelCanvas
          image={image}
          canvasRef={editor.canvasRef}
          zoom={zoom}
          grid={grid}
          onPointer={handlePointer}
        />
      </div>

      <form className="patch-form" onSubmit={handleModify}>
        <label htmlFor="patch-prompt">Modificar con IA</label>
        <textarea
          id="patch-prompt"
          value={patchPrompt}
          onChange={(event) => setPatchPrompt(event.target.value)}
          placeholder="Oscurece la parte inferior, añade raíces, cambia a tonos otoñales…"
          rows={2}
          maxLength={500}
          disabled={!image || busy}
        />
        <button className="secondary-button" type="submit" disabled={!image || busy}>
          {busy && controller.isPatching ? "Aplicando…" : "Aplicar cambio"}
        </button>
      </form>

      {previousImage && (
        <button className="secondary-button" type="button" onClick={restorePrevious}>
          Recuperar estado anterior
        </button>
      )}

      <button
        className="secondary-button"
        type="button"
        onClick={handleDownload}
        disabled={!image || busy}
      >
        Descargar PNG
      </button>

      {image && (
        <p className="resolution">
          Resolución: {image.width} × {image.height} píxeles
        </p>
      )}
    </div>
  );
}
