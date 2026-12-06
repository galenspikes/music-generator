# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Bundle the engine for the browser build.

Writes into OUT_DIR (a built frontend's dist folder):

- ``engine.zip`` — the engine package (``musicgen/``), the FastAPI app and
  the data they read (chord library, songs, seed presets, docs for the Docs
  tab). The CLI and the developer tools stay out.
  Taken from ``git ls-files``, so untracked files (personal presets,
  SoundFonts, output) never ship. The pure-Python PyPI dependencies are
  vendored in under ``_vendor/`` (downloaded here at build time), so starting
  the engine needs neither micropip nor PyPI.
- ``engine.json`` — what the worker loads: the Pyodide version, the Pyodide
  packages loaded at startup, what to load lazily per endpoint, and a build
  id that cache-busts engine.zip.

Usage: python webapp/shared/browser-engine/build_engine.py OUT_DIR
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

PYODIDE = "314.0.8"
# Shipped with Pyodide, loaded at startup (their dependencies come along).
PACKAGES = ["pyyaml", "packaging", "fastapi", "pydantic", "starlette"]
# Pure-Python wheels from PyPI, pinned, bundled into engine.zip under _vendor/.
VENDOR = ["mido==1.3.3", "python-multipart==0.0.34"]
# Loaded the first time an endpoint is used, not at startup: "packages" from
# Pyodide, "micropip" from PyPI. numpy is only needed by the in-process synth.
LAZY = {
    "/api/audio": {"packages": ["numpy"]},
    "/api/leadsheet/extract": {"micropip": ["pdfminer.six==20260107"]},
}
VENDOR_DIR = "_vendor"


def wanted(path: str) -> bool:
    """Is a tracked file part of the engine bundle? The engine package, the
    backend that serves it, and the data they read; not the CLI, the audio
    wrapper or the developer tools, which never run in the browser."""
    parts = path.split("/")
    top = parts[0]
    if top == "musicgen":
        return path.endswith(".py")
    if top == "library":                     # chord recipes, percussion, presets data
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


def vendor_files() -> list[tuple[str, bytes]]:
    """The VENDOR wheels' contents, as (path under _vendor/, bytes).
    Only pure-Python (py3-none-any) wheels are accepted."""
    out: list[tuple[str, bytes]] = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "--quiet",
                        "--no-deps", "--only-binary", ":all:", "-d", tmp, *VENDOR],
                       check=True)
        wheels = sorted(Path(tmp).glob("*.whl"))
        if len(wheels) != len(VENDOR):
            sys.exit(f"expected {len(VENDOR)} wheels, got {[w.name for w in wheels]}")
        for wheel in wheels:
            if not wheel.name.endswith("-py3-none-any.whl"):
                sys.exit(f"{wheel.name} is not pure Python; it can't be vendored")
            with zipfile.ZipFile(wheel) as wz:
                for name in sorted(wz.namelist()):
                    if not name.endswith("/"):
                        out.append((f"{VENDOR_DIR}/{name}", wz.read(name)))
    return out


def build(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = [(rel, (REPO / rel).read_bytes()) for rel in engine_files()]
    entries += vendor_files()
    digest = hashlib.sha256()
    with zipfile.ZipFile(out_dir / "engine.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, data in entries:
            digest.update(rel.encode() + b"\0" + data)
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    manifest = {
        "pyodide": PYODIDE, "packages": PACKAGES, "vendor": VENDOR_DIR,
        "lazy": LAZY, "build": digest.hexdigest()[:12], "files": len(entries),
    }
    (out_dir / "engine.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    m = build(Path(sys.argv[1]))
    size = (Path(sys.argv[1]) / "engine.zip").stat().st_size
    print(f"engine.zip: {m['files']} files, {size / 1024:.0f} KiB, build {m['build']}")
