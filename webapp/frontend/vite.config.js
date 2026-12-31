import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// The engine runs in the page under Pyodide (webapp/shared/browser-engine/), so
// the build is a static site. URLs are relative, so it can be served under any
// path: GitHub Pages and ./start-webapp both serve it at app/.
export default defineConfig({
  base: "./",
  plugins: [react()],
  resolve: {
    alias: { "@shared": path.resolve(__dirname, "../shared") },
  },
  worker: { format: "es" },
  build: {
    rolldownOptions: {
      // The player by itself, for the site's pages to import (site/story.js), and the
      // engine by itself, for the live page (site/live.html): each at an address of its own.
      input: { index: "index.html", player: path.resolve(__dirname, "../shared/sound/player.js"),
               engine: path.resolve(__dirname, "../shared/browser-engine/engine.js") },
      preserveEntrySignatures: "exports-only",
      output: { entryFileNames: (entry) => ({ player: "sound/player.js", engine: "engine.js" })[entry.name]
        ?? "assets/[name]-[hash].js" },
    },
  },
});
