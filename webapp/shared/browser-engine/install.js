// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Page side of the browser build: starts the engine worker and routes the
// app's same-origin fetch("/api/...") calls to it, so the React code is
// identical in the server and browser builds. Only built in when Vite runs
// with --mode browser (see each frontend's main.jsx).

const SPLASH_ID = "mg-engine-splash";

function splash(text, { error = false } = {}) {
  let el = document.getElementById(SPLASH_ID);
  if (!el) {
    el = document.createElement("div");
    el.id = SPLASH_ID;
    el.style.cssText =
      "position:fixed;inset:0;z-index:9999;display:flex;flex-direction:column;" +
      "align-items:center;justify-content:center;gap:.6rem;background:#101215;" +
      "color:#e8e2d4;font:15px/1.5 system-ui,sans-serif;text-align:center;padding:2rem";
    el.innerHTML =
      '<div data-k="t" role="status" style="font-size:1.1rem"></div>' +
      '<div data-k="s" style="opacity:.6;max-width:28rem"></div>';
    const intro = document.getElementById("intro"); // the page's own introduction
    if (intro) el.prepend(intro);
    document.body.appendChild(el);
  }
  el.querySelector('[data-k="t"]').textContent = text;
  el.querySelector('[data-k="s"]').textContent = error
    ? "Reload to try again. The engine needs a recent browser with WebAssembly."
    : "The music engine runs in your browser. The first visit downloads it, about 15 MB; later visits load from cache.";
}

export function installBrowserEngine() {
  const worker = new Worker(new URL("./engine-worker.js", import.meta.url), { type: "module" });
  const pending = new Map();
  let nextId = 1;

  splash("Starting the engine…");
  worker.onmessage = ({ data }) => {
    if (data.type === "status") splash(data.text);
    else if (data.type === "ready") {
      document.getElementById(SPLASH_ID)?.remove();
      const timings = { pageToBoot: Math.round(data.bootStart - performance.timeOrigin), ...data.timings };
      console.info("[engine] ready; ms since start, per phase:", timings);
    }
    else if (data.type === "failed") splash(`The engine failed to load: ${data.error}`, { error: true });
    else if (data.type === "response") {
      const resolve = pending.get(data.id);
      pending.delete(data.id);
      const empty = data.status === 204 || data.status === 304 || data.body.byteLength === 0;
      resolve(new Response(empty ? null : data.body, { status: data.status, headers: data.headers }));
    }
  };
  worker.postMessage({
    type: "boot",
    manifestUrl: new URL("engine.json", document.baseURI).href,
    engineUrl: new URL("engine.zip", document.baseURI).href,
  });

  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const href = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const url = new URL(href, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) {
      return realFetch(input, init);
    }
    const req = input instanceof Request ? new Request(input, init) : new Request(url, init);
    const body = req.method === "GET" || req.method === "HEAD"
      ? null : new Uint8Array(await req.arrayBuffer());
    const id = nextId++;
    const reply = new Promise((resolve) => pending.set(id, resolve));
    worker.postMessage(
      { type: "request", id, method: req.method, path: url.pathname,
        query: url.search.slice(1), headers: [...req.headers], body },
      body ? [body.buffer] : [],
    );
    return reply;
  };
}
