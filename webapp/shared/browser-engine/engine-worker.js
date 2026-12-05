// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The engine in a Web Worker: Pyodide runs the repo's own Python (the
// FastAPI app in webapp/backend/app.py, via inproc.py) so the browser build
// answers /api/* exactly like the server does. See ./install.js for the
// page side and ./build_engine.py for what engine.zip / engine.json hold.

let py = null;
let handlePy = null;
let micropip = null;
let manifest = null;
let ready = null;
let queue = Promise.resolve();
const installed = new Set();

const status = (text) => self.postMessage({ type: "status", text });

function syncfs(populate) {
  return new Promise((resolve, reject) =>
    py.FS.syncfs(populate, (err) => (err ? reject(err) : resolve())));
}

async function boot({ manifestUrl, engineUrl }) {
  manifest = await (await fetch(manifestUrl, { cache: "no-cache" })).json();
  const indexURL = `https://cdn.jsdelivr.net/pyodide/v${manifest.pyodide}/full/`;

  status("Loading the Python runtime…");
  const { loadPyodide } = await import(/* @vite-ignore */ `${indexURL}pyodide.mjs`);
  py = await loadPyodide({ indexURL });

  status("Loading the engine…");
  const zip = fetch(`${engineUrl}?v=${manifest.build}`).then((r) => {
    if (!r.ok) throw new Error(`engine.zip: HTTP ${r.status}`);
    return r.arrayBuffer();
  });
  await py.loadPackage([...manifest.packages, "micropip"], { messageCallback: () => {} });
  micropip = py.pyimport("micropip");
  await micropip.install(manifest.micropip);
  py.unpackArchive(await zip, "zip", { extractDir: "/engine" });

  // User data (presets, saved songs, progressions) persists per device in
  // IndexedDB; the engine's own files are read-only bundle contents.
  py.FS.mkdirTree("/data");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/data");
  await syncfs(true);

  status("Starting…");
  handlePy = await py.runPythonAsync(`
import os, sys, logging
sys.path[:0] = ["/engine", "/engine/webapp/backend"]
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
  await syncfs(false); // persist the first-boot seed
}

async function serve({ method, path, query, headers, body }) {
  await ready;
  for (const pkg of manifest.lazy?.[path] || []) {
    if (!installed.has(pkg)) {
      await micropip.install(pkg);
      installed.add(pkg);
    }
  }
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
      () => self.postMessage({ type: "ready" }),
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
