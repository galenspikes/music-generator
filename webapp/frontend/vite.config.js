import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// During dev the React app runs on :5173 and proxies /api (and /showcase, the
// scholarly landing page) to the FastAPI backend on :8753, so the browser
// talks to one origin.
//
// `vite build --mode browser` (npm run build:browser) is the serverless
// build: the engine runs in the page under Pyodide (webapp/shared/
// browser-engine/), relative URLs so it can be hosted under any subpath
// (GitHub Pages serves it at /music-generator/app/).
export default defineConfig(({ mode }) => ({
  base: mode === "browser" ? "./" : "/",
  plugins: [react()],
  resolve: {
    alias: { "@shared": path.resolve(__dirname, "../shared") },
  },
  worker: { format: "es" },
  server: {
    fs: { allow: [path.resolve(__dirname, "..")] },
    proxy: {
      "/api": "http://127.0.0.1:8753",
      "/showcase": "http://127.0.0.1:8753",
      "/sound/": "http://127.0.0.1:8753", // from the last `npm run build`
      "/soundfonts": "http://127.0.0.1:8753",
    },
  },
  build: {
    outDir: mode === "browser" ? "dist-browser" : "dist",
    rolldownOptions: {
      // The player by itself, for the home page (site/story.js) to import.
      input: { index: "index.html", player: path.resolve(__dirname, "../shared/sound/player.js") },
      preserveEntrySignatures: "exports-only",
      output: { entryFileNames: (entry) =>
        (entry.name === "player" ? "sound/player.js" : "assets/[name]-[hash].js") },
    },
  },
}));
