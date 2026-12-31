// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Serve the public site the way GitHub Pages lays it out (.github/workflows/pages.yml),
// for ./start-webapp and the browser tests alike:
//   /              -> site, with webapp/shared's visits.js, theme.css, icon.svg and fonts/
//   /app/          -> webapp/frontend/dist
//   /docs/         -> _site_docs, the docs site as MkDocs builds it (./start-webapp
//                     builds it; the browser tests don't need it)
//   /docs/…png     -> the docs' pictures, straight from docs/, so the Docs tab shows them
//                     whether or not the docs site is built
//   /build.json    -> says this is the development build, where the public site's says
//                     which nightly it is (pages.yml writes that one; webapp/shared/build.js)
//   anything else  -> site/404.html, as GitHub Pages answers an address that isn't there
//   /music-generator/… -> the same as at /, the public site's own addresses
// Usage: node webapp/serve.mjs [port]   (build the app with `npm run build` first)

import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const webapp = path.dirname(fileURLToPath(import.meta.url));
const MOUNTS = {
  "/app/": path.join(webapp, "frontend", "dist"),
  "/fonts/": path.join(webapp, "shared", "fonts"),
  "/docs/": path.join(webapp, "..", "_site_docs"),
  "/": path.join(webapp, "..", "site"), // last: it matches everything
};
// Single files from webapp/shared, published at the top of the site.
const FILES = {
  "/visits.js": path.join(webapp, "shared", "visits.js"),
  "/theme.css": path.join(webapp, "shared", "theme.css"),
  "/icon.svg": path.join(webapp, "shared", "icon.svg"),
  "/build.js": path.join(webapp, "shared", "build.js"),
};
const DOCS = path.join(webapp, "..", "docs");
const BUILD = JSON.stringify({ channel: "development" });
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
  ".css": "text/css", ".json": "application/json", ".webmanifest": "application/manifest+json",
  ".svg": "image/svg+xml", ".xml": "application/xml", ".png": "image/png", ".ico": "image/x-icon",
  ".zip": "application/zip", ".mid": "audio/midi", ".woff2": "font/woff2",
};

for (const mount of ["/app/", "/"]) {
  const dir = MOUNTS[mount];
  if (!existsSync(path.join(dir, "index.html"))) {
    console.error(`${dir} is missing: run "npm run build" in that app first (${mount})`);
    process.exit(1);
  }
}

const port = Number(process.argv[2] || 4173);
createServer((req, res) => {
  // The public site's own addresses work here too, as the 404 page's links and the docs'
  // visits.js ask for them.
  const pathname = new URL(req.url, "http://localhost").pathname.replace(/^\/music-generator(?=\/)/, "");
  if (pathname === "/build.json") {
    res.writeHead(200, { "content-type": TYPES[".json"], "cache-control": "no-store" });
    return res.end(BUILD);
  }
  if (`${pathname}/` in MOUNTS) {
    res.writeHead(301, { location: `${pathname}/` });
    return res.end();
  }
  // The docs' pictures, where the docs site publishes them (the Docs tab shows them).
  const docs = pathname.startsWith("/docs/") && pathname.endsWith(".png");
  const mount = docs ? "/docs/" : Object.keys(MOUNTS).find((m) => pathname.startsWith(m));
  const root = docs ? DOCS : MOUNTS[mount];
  let file = FILES[pathname] || path.join(root, decodeURIComponent(pathname.slice(mount.length)));
  if (![root, webapp].some((dir) => file.startsWith(dir))) { res.writeHead(403); return res.end(); }
  if (existsSync(file) && statSync(file).isDirectory()) file = path.join(file, "index.html");
  if (!existsSync(file)) {
    if (mount === "/docs/" && !existsSync(root)) {
      res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
      return res.end("The docs site isn't built here: ./start-webapp builds it.\n");
    }
    // GitHub Pages answers any address that isn't there with the site's 404.html.
    res.writeHead(404, { "content-type": TYPES[".html"] });
    return createReadStream(path.join(MOUNTS["/"], "404.html")).pipe(res);
  }
  res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
  createReadStream(file).pipe(res);
}).listen(port, "127.0.0.1", () => console.log(`serving the site and both apps on http://127.0.0.1:${port}/`));
