# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Where the engine's data lives: the repository folders it reads (the chord
and percussion library, the bundled songs) and the one the web app saves presets in. In the browser
build these are inside the unpacked engine bundle."""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LIBRARY_DIR = REPO_ROOT / "library"
SONGS_DIR = REPO_ROOT / "songs"
PRESETS_DIR = REPO_ROOT / "presets"
