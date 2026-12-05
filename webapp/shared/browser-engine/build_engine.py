# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Bundle the engine for the browser build.

Writes into OUT_DIR (a built frontend's dist folder):

- ``engine.zip`` — the tracked Python engine, the FastAPI app and the data
  it reads (chord library, songs, seed presets, docs for the Docs tab).
  Taken from ``git ls-files``, so untracked files (personal presets,
  SoundFonts, output) never ship.
- ``engine.json`` — what the worker loads: the Pyodide version, Pyodide
  packages, PyPI pins for micropip, packages loaded lazily per endpoint, and
  a build id that cache-busts engine.zip.

Usage: python webapp/shared/browser-engine/build_engine.py OUT_DIR
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

PYODIDE = "314.0.8"
# Shipped with Pyodide (loadPackage); their dependencies come along.
PACKAGES = ["numpy", "pyyaml", "packaging", "fastapi", "pydantic", "starlette"]
# Pure-Python wheels from PyPI (micropip), pinned.
MICROPIP = ["mido==1.3.3", "python-multipart==0.0.34"]
# Only fetched the first time the endpoint is used.
LAZY = {"/api/leadsheet/extract": ["pdfminer.six==20260107"]}


def wanted(path: str) -> bool:
    """Is a tracked file part of the engine bundle?"""
    parts = path.split("/")
    top = parts[0]
    if len(parts) == 1:                      # the engine's root modules
        return path.endswith(".py") or path == "config.json"
    if top == "library":
        return len(parts) == 2
    if top == "songs":
        return len(parts) == 2 and path.endswith(".yml")
    if top == "presets":                     # seed presets (copied to user storage)
        return path.endswith(".json")
    if top == "docs":                        # the Docs tab reads the markdown
        return path.endswith(".md")
    return len(parts) == 3 and path.startswith("webapp/backend/") and path.endswith(".py")


def engine_files() -> list[str]:
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, check=True,
                             capture_output=True, text=True).stdout.split("\0")
    return sorted(f for f in tracked if f and wanted(f))


def build(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = engine_files()
    digest = hashlib.sha256()
    with zipfile.ZipFile(out_dir / "engine.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            data = (REPO / rel).read_bytes()
            digest.update(rel.encode() + b"\0" + data)
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    manifest = {
        "pyodide": PYODIDE, "packages": PACKAGES, "micropip": MICROPIP,
        "lazy": LAZY, "build": digest.hexdigest()[:12], "files": len(files),
    }
    (out_dir / "engine.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    m = build(Path(sys.argv[1]))
    size = (Path(sys.argv[1]) / "engine.zip").stat().st_size
    print(f"engine.zip: {m['files']} files, {size / 1024:.0f} KiB, build {m['build']}")
