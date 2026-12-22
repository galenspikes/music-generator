import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Standalone ChordBuilder instrument (part of Capricorn) — its own
// Vite project (separate PWA scope from webapp/frontend) sharing only the
// backend API and a few trivial fetch wrappers in webapp/shared/. The engine
// runs in the page under Pyodide (webapp/shared/browser-engine/) and all URLs
// are relative, so it can be served under any path: GitHub Pages and
// ./start-webapp both serve it at chordbuilder/.
export default defineConfig(() => {
  const scope = "./";
  return {
    base: scope,
    plugins: [
      react(),
      VitePWA({
        registerType: "autoUpdate",
        includeAssets: ["icons/icon-192.png", "icons/icon-512.png"],
        manifest: {
          name: "ChordBuilder",
          short_name: "ChordBuilder",
          description: "A tap-driven chord-progression instrument and library, part of Capricorn.",
          start_url: scope,
          scope,
          display: "standalone",
          background_color: "#101215",
          theme_color: "#101215",
          icons: [
            { src: "icons/icon-192.png", sizes: "192x192", type: "image/png" },
            { src: "icons/icon-512.png", sizes: "512x512", type: "image/png" },
            {
              src: "icons/icon-maskable-512.png",
              sizes: "512x512",
              type: "image/png",
              purpose: "maskable",
            },
          ],
        },
        workbox: {
          // Only precache this app's own build output; API responses are
          // handled by the runtime routes below.
          globPatterns: ["**/*.{js,css,html,svg,png,ico}"],
          runtimeCaching: [
            {
              urlPattern: /\/api\/(vocab|recipes)$/,
              handler: "StaleWhileRevalidate",
              options: { cacheName: "chords-catalogue" },
            },
          ],
        },
      }),
    ],
    resolve: {
      alias: {
        "@shared": path.resolve(__dirname, "../shared"),
      },
    },
    worker: { format: "es" },
  };
});
