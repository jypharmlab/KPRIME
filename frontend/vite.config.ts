import { rm } from "node:fs/promises";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

function cleanDist(): Plugin {
  let outDir = "";
  return {
    name: "clean-dist",
    apply: "build",
    configResolved(config) {
      outDir = config.build.outDir;
    },
    async buildStart() {
      await rm(outDir, { recursive: true, force: true });
    },
  };
}

export default defineConfig({
  plugins: [react(), cleanDist()],
  build: { emptyOutDir: false },
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
