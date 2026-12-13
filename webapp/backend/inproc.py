# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Serve the FastAPI app in-process: no socket, no server, no threads.

This is the transport for the browser build (the engine running under
Pyodide in a Web Worker, see webapp/shared/browser-engine/). The page's
``fetch("/api/...")`` calls are forwarded to the worker, which calls
:func:`handle` — so the browser build runs the *same* ``app.py`` endpoints,
validation and error envelopes as the server, not a re-implementation.

- :func:`handle` drives one HTTP request through the ASGI app and returns
  ``(status, headers, body)``.
- :func:`use_inline_threadpool` makes sync endpoints run inline (Starlette
  would hand them to a thread pool; Pyodide has no threads).
- :func:`configure_storage` points user data (presets and saved
  songs) at a per-device directory and seeds it on first use.
- :func:`saves_user_data` says which requests change that data, so the worker
  knows when to store it.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from urllib.parse import unquote

import app as backend
from musicgen.web import storage


def use_inline_threadpool() -> None:
    """Run sync endpoints on the event loop instead of a worker thread.
    Fine when there is one caller at a time (a browser tab); required where
    threads don't exist (Pyodide)."""
    import fastapi.dependencies.utils
    import fastapi.routing
    import starlette.concurrency

    async def run_inline(func, *args, **kwargs):
        return func(*args, **kwargs)

    for module in (starlette.concurrency, fastapi.routing,
                   fastapi.dependencies.utils):
        if hasattr(module, "run_in_threadpool"):
            module.run_in_threadpool = run_inline


def configure_storage(data_dir: str | Path) -> None:
    """Keep presets and user songs under ``data_dir``.

    The first time (no ``.seeded`` marker) the bundled presets are copied in,
    so a fresh device starts with the same presets the server ships; after
    that the directory is the user's — a deleted seed preset stays deleted."""
    data = Path(data_dir)
    presets = data / "presets"
    marker = data / ".seeded"
    if not marker.exists():
        presets.mkdir(parents=True, exist_ok=True)
        for seed in sorted(storage.PRESETS_DIR.glob("*.json")):
            if not (presets / seed.name).exists():
                shutil.copy2(seed, presets / seed.name)
        marker.write_text("1\n")
    storage.PRESETS_DIR = presets
    storage.USER_SONGS_DIR = data / "songs"


def saves_user_data(method: str, path: str) -> bool:
    """Whether a request can change what's under the storage directory. The
    worker stores the directory after these requests only."""
    return (method.upper() not in ("GET", "HEAD")
            and path.startswith(("/api/presets/", "/api/songs/")))


async def handle(method: str, path: str, query: str = "",
                 headers: list[tuple[str, str]] | None = None,
                 body: bytes = b"") -> tuple[int, list[tuple[str, str]], bytes]:
    """Run one HTTP request through the ASGI app; return (status, headers,
    body). ``path`` is the URL path (``/api/...``) as it is in the URL, where a
    space is ``%20``; ``query`` the raw query string without the ``?``."""
    raw_headers = [(k.lower().encode("latin-1"), v.encode("latin-1"))
                   for k, v in (headers or [])]
    if not any(k == b"content-length" for k, _ in raw_headers):
        raw_headers.append((b"content-length", str(len(body)).encode()))
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1", "method": method.upper(), "scheme": "http",
        "path": unquote(path), "raw_path": path.encode("utf-8"),
        "query_string": query.encode("latin-1"), "root_path": "",
        "headers": raw_headers, "client": ("browser", 0),
        "server": ("browser", 80),
    }
    pending = [{"type": "http.request", "body": body, "more_body": False}]
    status = 500
    out_headers: list[tuple[str, str]] = []
    chunks: list[bytes] = []

    async def receive():
        return pending.pop(0) if pending else {"type": "http.disconnect"}

    async def send(message):
        nonlocal status, out_headers
        if message["type"] == "http.response.start":
            status = message["status"]
            out_headers = [(k.decode("latin-1"), v.decode("latin-1"))
                           for k, v in message.get("headers", [])]
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await backend.app(scope, receive, send)
    return status, out_headers, b"".join(chunks)
