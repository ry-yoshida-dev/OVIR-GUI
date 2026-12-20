import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const backend = process.env.OVIR_GUI_BACKEND ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
    dedupe: ["react", "react-dom"],
  },
  build: {
    outDir: "../src/ovir_gui/web/static",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1024,
  },
  test: {
    // Logic runs in Node; hooks and components run in a simulated browser, which takes longer to start.
    projects: [
      { extends: true, test: { name: "logic", include: ["src/**/*.test.ts"], environment: "node" } },
      { extends: true, test: { name: "dom", include: ["src/**/*.test.tsx"], environment: "happy-dom" } },
    ],
  },
  server: {
    proxy: {
      "/api": { target: backend, ws: true },
    },
  },
});
