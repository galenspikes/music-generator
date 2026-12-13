// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The engine in a Web Worker: Pyodide runs the repo's own Python (the
// FastAPI app in webapp/backend/app.py, via inproc.py) so the browser build
// answers /api/* exactly like the server does. See ./install.js for the
// page side and ./build_engine.py for what engine.zip / engine.json hold.

let py = null;
let handlePy = null;
let savesUserData = null;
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

// User data (presets, saved songs) is in IndexedDB, shared by every open tab
// of both apps. The engine works on a copy of it, the files in /data, and each
// of these makes one side match the other exactly, deletions included. So
// storing a copy that isn't up to date deletes what other tabs have saved:
// always load, change and store under one lock.
const syncfs = (fromStorage) => new Promise((resolve, reject) =>
  py.FS.syncfs(fromStorage, (err) => (err ? reject(err) : resolve())));
const loadUserData = () => syncfs(true);
const storeUserData = () => syncfs(false);

/** Run `fn` while no other tab is loading or storing user data. (A page that
 *  isn't served securely has no locks; it runs without.) */
const withUserDataLock = (fn) =>
  (navigator.locks ? navigator.locks.request("mg-user-data", fn) : fn());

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

  status("Starting…");
  await py.runPythonAsync(`
import os, sys, logging
sys.path[:0] = ["/engine", "/engine/webapp/backend", "/engine/${manifest.vendor}"]
os.chdir("/engine")
logging.getLogger().setLevel(logging.WARNING)
import inproc
from pyodide.ffi import to_js
inproc.use_inline_threadpool()

async def _handle(method, path, query, headers, body):
    status, hdrs, out = await inproc.handle(
        method, path, query, [tuple(h) for h in headers.to_py()],
        bytes(body.to_py()) if body is not None else b"")
    return to_js([status, [list(h) for h in hdrs], memoryview(out)])
`);
  handlePy = py.globals.get("_handle");
  savesUserData = py.runPython("inproc.saves_user_data");
  mark("import");

  py.FS.mkdirTree("/data");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/data");
  await withUserDataLock(async () => {
    await loadUserData();
    py.runPython(`inproc.configure_storage("/data")`); // adds the bundled presets on a first visit
    await storeUserData();
  });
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
  const handle = async () => {
    const res = await handlePy(method, path, query, headers, body ?? undefined); // undefined -> None
    const [code, hdrs, view] = res;
    return { status: code, headers: hdrs, body: new Uint8Array(view) }; // copy out of the Python heap
  };
  if (savesUserData(method, path)) {
    return withUserDataLock(async () => {
      await loadUserData();
      const res = await handle();
      if (res.status < 400) await storeUserData();
      return res;
    });
  }
  // Anything else only reads, and a render can take seconds: don't make the
  // other tabs wait for it.
  await withUserDataLock(loadUserData);
  return handle();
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
    // no request sees another's half-loaded user data.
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
