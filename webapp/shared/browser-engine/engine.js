// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The engine, started in its worker (./engine-worker.js), for any page: the instrument
// (./install.js puts its /api calls through it) and the live page, which imports it from
// the instrument's build (app/engine.js) and asks it for takes.

/** Start the engine from its two files, engine.json and engine.zip (./build_engine.py).
 *  `request(method, path, body)` answers as app.py does, with a Response; the body is
 *  bytes or text. `onStatus(text)` hears how far it has got while it starts, and `ready`
 *  settles once it has started (with how long each step took) or couldn't. */
export function startEngine({ manifestUrl, engineUrl, onStatus = () => {} }) {
  const worker = new Worker(new URL("./engine-worker.js", import.meta.url), { type: "module" });
  const pending = new Map();
  let nextId = 1;
  let started, failed;
  const ready = new Promise((resolve, reject) => { started = resolve; failed = reject; });
  worker.onmessage = ({ data }) => {
    if (data.type === "status") onStatus(data.text);
    else if (data.type === "ready") started(data);
    else if (data.type === "failed") failed(new Error(data.error));
    else if (data.type === "response") {
      const resolve = pending.get(data.id);
      pending.delete(data.id);
      const empty = data.status === 204 || data.status === 304 || data.body.byteLength === 0;
      resolve(new Response(empty ? null : data.body, { status: data.status, headers: data.headers }));
    }
  };
  worker.postMessage({ type: "boot", manifestUrl, engineUrl });

  const request = (method, path, body = null) => {
    const bytes = typeof body === "string" ? new TextEncoder().encode(body) : body;
    const id = nextId++;
    const reply = new Promise((resolve) => pending.set(id, resolve));
    worker.postMessage({ type: "request", id, method, path, body: bytes }, bytes ? [bytes.buffer] : []);
    return reply;
  };
  return { ready, request };
}
