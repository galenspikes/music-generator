// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The engine in a Web Worker: Pyodide runs the repo's own Python (the
// FastAPI app in webapp/backend/app.py, via inproc.py) so the browser build
// answers /api/* exactly like the server does. See ./install.js for the
// page side and ./build_engine.py for what engine.zip / engine.json hold.

let py = null;
let handlePy = null;
let manifest = null;
let ready = null;
let queue = Promise.resolve();
const lazyLoaded = new Set();

const status = (text) => self.postMessage({ type: "status", text });

// Milliseconds since boot started, per phase; reported with "ready" and
// logged by install.js, so startup regressions are visible in the console.
const timings = {};
let t0 = 0;
const mark = (phase) => { timings[phase] = Math.round(performance.now() - t0); };

function syncfs(populate) {
  return new Promise((resolve, reject) =>
    py.FS.syncfs(populate, (err) => (err ? reject(err) : resolve())));
}

async function boot({ manifestUrl, engineUrl }) {
  t0 = performance.now();
  manifest = await (await fetch(manifestUrl, { cache: "no-cache" })).json();
  mark("manifest");
  const indexURL = `https://cdn.jsdelivr.net/pyodide/v${manifest.pyodide}/full/`;

  status("Loading the Python runtime…");
  const { loadPyodide } = await import(/* @vite-ignore */ `${indexURL}pyodide.mjs`);
  py = await loadPyodide({ indexURL });
  mark("runtime");

  status("Loading the engine…");
  const zip = fetch(`${engineUrl}?v=${manifest.build}`).then((r) => {
    if (!r.ok) throw new Error(`engine.zip: HTTP ${r.status}`);
    return r.arrayBuffer();
  });
  // PyPI dependencies are vendored into engine.zip, so startup needs only
  // Pyodide's own packages: no micropip, no PyPI.
  await py.loadPackage(manifest.packages, { messageCallback: () => {} });
  mark("packages");
  py.unpackArchive(await zip, "zip", { extractDir: "/engine" });
  mark("engine");

  // User data (presets, saved songs, progressions) persists per device in
  // IndexedDB; the engine's own files are read-only bundle contents.
  py.FS.mkdirTree("/data");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/data");
  await syncfs(true);
  mark("storage");

  status("Starting…");
  handlePy = await py.runPythonAsync(`
import os, sys, logging
sys.path[:0] = ["/engine", "/engine/webapp/backend", "/engine/${manifest.vendor}"]
os.chdir("/engine")
logging.getLogger().setLevel(logging.WARNING)
import inproc
from pyodide.ffi import to_js
inproc.use_inline_threadpool()
inproc.configure_storage("/data")

async def _handle(method, path, query, headers, body):
    status, hdrs, out = await inproc.handle(
        method, path, query, [tuple(h) for h in headers.to_py()],
        bytes(body.to_py()) if body is not None else b"")
    return to_js([status, [list(h) for h in hdrs], memoryview(out)])
_handle
`);
  mark("import");
  await syncfs(false); // persist the first-boot seed
  mark("ready");
}

// Dependencies only some endpoints need (numpy for /api/audio, the PDF
// reader for lead-sheet import) load on that endpoint's first call.
async function loadLazy(path) {
  const need = manifest.lazy?.[path];
  if (!need || lazyLoaded.has(path)) return;
  if (need.packages?.length) await py.loadPackage(need.packages, { messageCallback: () => {} });
  if (need.micropip?.length) {
    await py.loadPackage("micropip", { messageCallback: () => {} });
    await py.pyimport("micropip").install(need.micropip);
  }
  lazyLoaded.add(path);
}

async function serve({ method, path, query, headers, body }) {
  await ready;
  await loadLazy(path);
  const res = await handlePy(method, path, query, headers, body ?? undefined); // undefined -> None
  const [code, hdrs, view] = res;
  const out = new Uint8Array(view); // copy out of the Python heap
  if (method !== "GET" && method !== "HEAD" && code < 400) await syncfs(false);
  return { status: code, headers: hdrs, body: out };
}

self.onmessage = ({ data }) => {
  if (data.type === "boot") {
    ready = boot(data);
    ready.then(
      () => self.postMessage({ type: "ready", timings, bootStart: performance.timeOrigin + t0 }),
      (err) => self.postMessage({ type: "failed", error: String(err?.message || err) }),
    );
    return;
  }
  if (data.type === "request") {
    // One request at a time: the engine is single-threaded anyway, and it
    // keeps the IndexedDB syncs ordered.
    queue = queue.then(() => serve(data)).then(
      (res) => self.postMessage({ type: "response", id: data.id, ...res }, [res.body.buffer]),
      (err) => {
        const body = new TextEncoder().encode(
          JSON.stringify({ detail: `In-browser engine error: ${err?.message || err}` }));
        self.postMessage({ type: "response", id: data.id, status: 503,
          headers: [["content-type", "application/json"]], body }, [body.buffer]);
      },
    );
  }
};
