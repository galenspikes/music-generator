// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Serve the public site the way GitHub Pages lays it out (.github/workflows/pages.yml),
// for ./start-webapp and the browser tests alike:
//   /              -> site (and webapp/shared/visits.js)
//   /app/          -> webapp/frontend/dist-browser
//   /chordbuilder/ -> webapp/chords-frontend/dist-browser
// Usage: node webapp/serve.mjs [port]   (build both apps with `npm run build:browser` first)

import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const webapp = path.dirname(fileURLToPath(import.meta.url));
const MOUNTS = {
  "/app/": path.join(webapp, "frontend", "dist-browser"),
  "/chordbuilder/": path.join(webapp, "chords-frontend", "dist-browser"),
  "/": path.join(webapp, "..", "site"), // last: it matches everything
};
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
  ".css": "text/css", ".json": "application/json", ".webmanifest": "application/manifest+json",
  ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
  ".zip": "application/zip", ".mid": "audio/midi",
};

for (const [mount, dir] of Object.entries(MOUNTS)) {
  if (!existsSync(path.join(dir, "index.html"))) {
    console.error(`${dir} is missing: run "npm run build:browser" in that app first (${mount})`);
    process.exit(1);
  }
}

const port = Number(process.argv[2] || 4173);
createServer((req, res) => {
  const { pathname } = new URL(req.url, "http://localhost");
  if (`${pathname}/` in MOUNTS) {
    res.writeHead(301, { location: `${pathname}/` });
    return res.end();
  }
  const mount = Object.keys(MOUNTS).find((m) => pathname.startsWith(m));
  let file = pathname === "/visits.js" ? path.join(webapp, "shared", "visits.js")
    : path.join(MOUNTS[mount], decodeURIComponent(pathname.slice(mount.length)));
  if (![MOUNTS[mount], webapp].some((dir) => file.startsWith(dir))) { res.writeHead(403); return res.end(); }
  if (existsSync(file) && statSync(file).isDirectory()) file = path.join(file, "index.html");
  if (!existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
  createReadStream(file).pipe(res);
}).listen(port, "127.0.0.1", () => console.log(`serving the site and both apps on http://127.0.0.1:${port}/`));
