// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// CI smoke test for the browser build: load a built engine.zip + engine.json
// into Pyodide (under Node, the same runtime the page's worker uses) and
// drive the API through inproc.handle, as the worker does.
//
// Usage: node smoke.mjs DIST_DIR PYODIDE_PACKAGE_DIR
//   DIST_DIR             a dist-browser folder (holds engine.zip, engine.json)
//   PYODIDE_PACKAGE_DIR  node_modules/pyodide of the version engine.json pins

import { readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [dist, pyodideDir] = process.argv.slice(2);
if (!dist || !pyodideDir) {
  console.error("usage: node smoke.mjs DIST_DIR PYODIDE_PACKAGE_DIR");
  process.exit(2);
}
const manifest = JSON.parse(readFileSync(path.join(dist, "engine.json"), "utf8"));
const { loadPyodide, version } = await import(pathToFileURL(path.join(pyodideDir, "pyodide.mjs")).href);
if (version !== manifest.pyodide) {
  console.error(`pyodide ${version} installed, engine.json pins ${manifest.pyodide}`);
  process.exit(1);
}

const py = await loadPyodide();
// Startup exactly as the worker does it: Pyodide packages + the bundle.
await py.loadPackage(manifest.packages, { messageCallback: () => {} });
py.unpackArchive(new Uint8Array(readFileSync(path.join(dist, "engine.zip"))), "zip", { extractDir: "/engine" });

let report;
try {
  report = await py.runPythonAsync(`
import json, os, sys, logging
logging.disable(logging.CRITICAL)
sys.path[:0] = ["/engine", "/engine/webapp/backend", "/engine/${manifest.vendor}"]
os.chdir("/engine")
import inproc
inproc.use_inline_threadpool()
inproc.configure_storage("/data")

async def call(method, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else b""
    hdrs = [("content-type", "application/json")] if payload is not None else []
    return await inproc.handle(method, path, "", hdrs, body)

checks = {}
async def check(name, method, path, payload=None, want=200):
    status, _h, body = await call(method, path, payload)
    checks[name] = status
    assert status == want, f"{name}: HTTP {status} {body[:300]!r}"
    return body

assert "numpy" not in sys.modules, "numpy must not be imported at startup"
assert "micropip" not in sys.modules, "micropip must not be needed at startup"
await check("health", "GET", "/api/health")
await check("schema", "GET", "/api/schema")
await check("generate", "POST", "/api/generate", {"spec": {"vamp": "C::maj7", "seconds": 4}})
await check("bad chord -> 422", "POST", "/api/generate", {"spec": {"keys": "Q::zz"}}, want=422)
await check("song", "GET", "/api/songs/kiss")

await check("save preset", "POST", "/api/presets/smoke", {"spec": {"keys": "C::maj7"}})
assert "smoke" in (await check("list presets", "GET", "/api/presets")).decode()
await check("save progression", "POST", "/api/progressions/smoke", {"keys": "C::maj7"})
await check("docs", "GET", "/api/docs")
assert len(json.loads(await check("theory demos", "GET", "/api/demos"))["demos"]) > 0
json.dumps(checks)
`);
  // The lazily-loaded dependencies, loaded the way the worker does.
  for (const need of Object.values(manifest.lazy || {})) {
    if (need.packages?.length) await py.loadPackage(need.packages, { messageCallback: () => {} });
    if (need.micropip?.length) {
      await py.loadPackage("micropip", { messageCallback: () => {} });
      await py.pyimport("micropip").install(need.micropip);
    }
  }
  report = JSON.stringify({ ...JSON.parse(report), ...JSON.parse(await py.runPythonAsync(`
checks = {}
await check("audio (lazy numpy)", "POST", "/api/audio", {"spec": {"vamp": "C::maj7", "seconds": 1}})
import leadsheet_extract, pdfminer  # the lazily-installed PDF reader imports
json.dumps(checks)
`)) });
} catch (err) {
  // Print the Python traceback only; the default dump includes Pyodide's
  // minified source.
  console.error(String(err?.message || err));
  process.exit(1);
}
console.log(`engine ${manifest.build} on pyodide ${version}:`, report);
