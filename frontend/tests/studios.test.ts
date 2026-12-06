import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import DemoStudio from "../components/DemoStudio";
import LocalStudio from "../components/LocalStudio";
import type { PixelForgeController } from "../hooks/usePixelForge";
import type { AppConfig } from "../types";

const config: AppConfig = {
  mode: "demo",
  provider: "demo",
  model: null,
  model_available: true,
  model_message: "",
  server_key_configured: true,
  demo_available: true,
  guest_limit: 10,
  remaining: 7,
  provider_available: true,
};

const noop = () => {};
const controller = {
  apiKey: "",
  hasKey: false,
  prompt: "",
  size: 32,
  image: null,
  error: null,
  isGenerating: false,
  isPatching: false,
  askForKey: false,
  busy: false,
  patchPrompt: "",
  previousImage: null,
  zoom: 8,
  grid: true,
  remaining: 7,
  setApiKey: noop,
  setPrompt: noop,
  setSize: noop,
  setError: noop,
  setRemaining: noop,
  setPatchPrompt: noop,
  setZoom: noop,
  setGrid: noop,
  editor: {
    tool: "pencil",
    color: "#000000",
    state: null,
    canvasRef: { current: null },
    setTool: noop,
    setColor: noop,
    undo: noop,
    redo: noop,
    getBase64: () => null,
    applyAt: noop,
    pickAt: noop,
    manualEdits: [],
  },
  handleCreate: noop,
  handleModify: noop,
  handlePointer: noop,
  handleDownload: noop,
  restorePrevious: noop,
} as unknown as PixelForgeController;

describe("interface separation", () => {
  it("Demo Studio never renders an API key field or provider settings", () => {
    const html = renderToStaticMarkup(
      createElement(DemoStudio, {
        config,
        controller,
        notice: null,
        loading: false,
      }),
    );
    expect(html).toContain("Demo Studio");
    expect(html).toContain("Te quedan 7 de 10");
    expect(html).not.toContain('id="api-key"');
    expect(html).not.toContain('type="password"');
    expect(html).not.toContain("openai-compatible");
    expect(html).toContain("Modificar con IA");
    expect(html).toContain("Descargar PNG");
  });

  it("Local Studio keeps the advanced API key field", () => {
    const html = renderToStaticMarkup(
      createElement(LocalStudio, { controller, notice: null, loading: false }),
    );
    expect(html).toContain("Local Studio");
    expect(html).toContain("api-key");
    expect(html).toContain("API key de tu IA");
    expect(html).toContain("Modificar con IA");
    expect(html).toContain("Descargar PNG");
  });

  it("a demo configuration problem is shown without technical details", () => {
    const broken = { ...config, demo_available: false, remaining: null };
    const html = renderToStaticMarkup(
      createElement(DemoStudio, {
        config: broken,
        controller,
        notice: "La demo pública no está disponible temporalmente.",
        loading: false,
      }),
    );
    expect(html).toContain("no está disponible temporalmente");
    expect(html).not.toContain("DEMO_API_KEY");
    expect(html).not.toContain("DEMO_COOKIE_SECRET");
  });
});
