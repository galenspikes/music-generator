import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Standalone ChordBuilder instrument (powered by Music Generator) — its own
// Vite project (separate PWA scope from webapp/frontend) sharing only the
// backend API and a few trivial fetch wrappers in webapp/shared/. During dev
// it runs on :5174 and proxies /api (and /showcase) to the FastAPI backend on
// :8753, same pattern as the main webapp's vite.config.js.
//
// `vite build --mode browser` (npm run build:browser) is the serverless build:
// the engine runs in the page under Pyodide (webapp/shared/browser-engine/)
// and all URLs are relative, so GitHub Pages can host it under a subpath.
export default defineConfig(({ mode }) => {
  const scope = mode === "browser" ? "./" : "/chords/";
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
          description: "A tap-driven chord-progression instrument and library, powered by Music Generator.",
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
          // Only precache this app's own build output; API responses and
          // soundfont samples are handled by the runtime routes below.
          globPatterns: ["**/*.{js,css,html,svg,png,ico}"],
          runtimeCaching: [
            {
              urlPattern: /\/api\/(vocab|recipes)$/,
              handler: "StaleWhileRevalidate",
              options: { cacheName: "chords-catalogue" },
            },
            {
              urlPattern: /\/api\/progressions/,
              handler: "NetworkFirst",
              options: { cacheName: "chords-progressions", networkTimeoutSeconds: 3 },
            },
            {
              // The soundfont sample host smplr's Soundfont() instrument fetches
              // from (see webapp/shared: audio.js) — cache aggressively so the
              // instrument works offline after first load.
              urlPattern: ({ url }) =>
                url.hostname === "gleitz.github.io" || url.hostname === "goldst.dev",
              handler: "CacheFirst",
              options: {
                cacheName: "chords-soundfont-samples",
                expiration: { maxEntries: 300, maxAgeSeconds: 60 * 60 * 24 * 30 },
                cacheableResponse: { statuses: [0, 200] },
              },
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
    server: {
      port: 5174,
      fs: { allow: [path.resolve(__dirname, "..")] },
      proxy: {
        "/api": "http://127.0.0.1:8753",
        "/showcase": "http://127.0.0.1:8753",
      },
    },
    worker: { format: "es" },
    build: { outDir: mode === "browser" ? "dist-browser" : "dist" },
  };
});
