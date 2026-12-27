# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Answer the page's calls to the engine in-process: no socket, no server.

This is how the web app reaches the engine (running under Pyodide in a Web
Worker, see webapp/shared/browser-engine/). The page's ``fetch("/api/...")``
calls are forwarded to the worker, which calls :func:`handle`, so the app gets
``app.py``'s own answers and error envelopes, the ones the tests check.

- :func:`handle` answers one call: it finds the function in ``app.ROUTES``, checks
  the body's fields against its arguments and returns ``(status, headers, body)``.
- :func:`configure_storage` points user data (presets and saved
  songs) at a per-device directory and seeds it on first use.
- :func:`saves_user_data` says which requests change that data, so the worker
  knows when to store it.
"""

from __future__ import annotations

import inspect
import json
import re
import typing
from pathlib import Path
from urllib.parse import unquote

import app as backend
from musicgen.web import storage

JSON = [("content-type", "application/json")]
_MISSING = object()
_KINDS = {dict: "an object", str: "text"}


def _pattern(path: str) -> re.Pattern:
    """``/api/songs/{name}`` as a regular expression: ``{name}`` takes one part of
    the path, ``{name:path}`` the rest of it."""
    out, end = "", 0
    for m in re.finditer(r"\{(\w+)(:path)?\}", path):
        out += re.escape(path[end:m.start()]) + f"(?P<{m[1]}>{'.+' if m[2] else '[^/]+'})"
        end = m.end()
    return re.compile(out + re.escape(path[end:]))


# Each route: method, its path as a pattern, the function, and the function's
# arguments with their types (body fields are checked against these).
_ROUTES = [(method, _pattern(path), fn, inspect.signature(fn).parameters,
            typing.get_type_hints(fn))
           for method, path, fn in backend.ROUTES]


def _kind(hint) -> str:
    return " or ".join("null" if t is type(None) else _KINDS[t]
                       for t in typing.get_args(hint) or (hint,))


def _arguments(params, hints, names: dict, body: dict) -> dict:
    """The function's arguments: the path's names, then the body's fields, each
    present unless it has a default and of the type it says."""
    args = dict(names)
    for name, param in params.items():
        if name in names:
            continue
        value = body.get(name, _MISSING)
        if value is _MISSING:
            if param.default is inspect.Parameter.empty:
                raise backend.ApiError(422, f"{name} is missing")
            continue
        if not isinstance(value, hints[name]):
            raise backend.ApiError(422, f"{name} must be {_kind(hints[name])}")
        args[name] = value
    return args


def _reply(status: int, content) -> tuple[int, list[tuple[str, str]], bytes]:
    return status, JSON, json.dumps(content, ensure_ascii=False, allow_nan=False,
                                    separators=(",", ":")).encode()


def handle(method: str, path: str,
           body: bytes = b"") -> tuple[int, list[tuple[str, str]], bytes]:
    """Answer one call; return (status, headers, body). ``path`` is the URL path
    (``/api/...``) as it is in the URL, where a space is ``%20``; ``body`` the
    request's JSON, or nothing."""
    path, method = unquote(path), method.upper()
    found = False
    for route_method, pattern, fn, params, hints in _ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        found = True
        if route_method != method:
            continue
        try:
            fields = json.loads(body) if body else {}
        except json.JSONDecodeError:
            fields = None
        try:
            if not isinstance(fields, dict):
                raise backend.ApiError(422, "The request's body must be a JSON object")
            return _reply(200, fn(**_arguments(params, hints, match.groupdict(), fields)))
        except backend.ApiError as exc:
            return _reply(exc.status, {"detail": exc.detail})
    return _reply(405, {"detail": "Method Not Allowed"}) if found else \
        _reply(404, {"detail": "Not Found"})


def configure_storage(data_dir: str | Path) -> None:
    """Keep presets and user songs under ``data_dir``."""
    storage.PRESETS_DIR = Path(data_dir) / "presets"
    storage.USER_SONGS_DIR = Path(data_dir) / "songs"


def saves_user_data(method: str, path: str) -> bool:
    """Whether a request can change what's under the storage directory. The
    worker stores the directory after these requests only."""
    return (method.upper() != "GET"
            and path.startswith(("/api/presets", "/api/songs")))
