// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// CI smoke test for the browser build: load a built engine.zip + engine.json
// into Pyodide (under Node, the same runtime the page's worker uses) and
// answer calls through inproc.handle, as the worker does.
//
// Usage: node smoke.mjs DIST_DIR PYODIDE_PACKAGE_DIR
//   DIST_DIR             a dist folder (holds engine.zip, engine.json)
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
inproc.configure_storage("/data")

checks = {}
def check(name, method, path, payload=None, want=200):
    body = json.dumps(payload).encode() if payload is not None else b""
    status, _h, body = inproc.handle(method, path, body)
    checks[name] = status
    assert status == want, f"{name}: HTTP {status} {body[:300]!r}"
    return body

assert "micropip" not in sys.modules, "micropip must not be needed at startup"
check("health", "GET", "/api/health")
check("schema", "GET", "/api/schema")
check("generate", "POST", "/api/generate", {"spec": {"vamp": "C::maj7", "seconds": 4}})
check("bad chord -> 422", "POST", "/api/generate", {"spec": {"keys": "Q::zz"}}, want=422)
check("save song", "POST", "/api/songs/smoke", {"song": {"sections": [{"keys": "C::maj7"}]}})
check("song", "GET", "/api/songs/smoke")

check("save preset", "POST", "/api/presets/smoke", {"spec": {"keys": "C::maj7"}})
assert "smoke" in (check("list presets", "GET", "/api/presets")).decode()
check("docs", "GET", "/api/docs")
json.dumps(checks)
`);
} catch (err) {
  // Print the Python traceback only; the default dump includes Pyodide's
  // minified source.
  console.error(String(err?.message || err));
  process.exit(1);
}
console.log(`engine ${manifest.build} on pyodide ${version}:`, report);
