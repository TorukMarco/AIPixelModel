import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Vitest does not inherit Next.js' tsconfig paths automatically.
export default defineConfig({
  esbuild: {
    jsx: "automatic",
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
    },
  },
  test: {
    environment: "node",
  },
});
