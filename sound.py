# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""What everything plays with: FluidSynth, its settings and the default SoundFont.

``webapp/shared/sound/settings.json`` has the settings, by FluidSynth's names. The
browser reads the same file, and a test compares the two by their audio.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent
SOUNDFONTS_DIR = REPO / "SoundFonts"
SETTINGS = json.loads(
    (REPO / "webapp" / "shared" / "sound" / "settings.json").read_text(encoding="utf-8"))

FONT = SOUNDFONTS_DIR / "MuseScore_General.sf3"
FONT_URL = "https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/"
FONT_SHA256 = "5b85b6c2c61d10b2b91cddd41efcce7b25cd31c8271d511c73afafbef20b6fa3"

# Older ones lack the reverb the browser has, and play .sf3 files out of balance.
OLDEST_FLUIDSYNTH = (2, 6, 2)


def find_tool(name: str) -> str | None:
    """Locate a CLI tool by absolute path then PATH (so it works even when the
    caller's PATH is minimal — the bug that bit the old shell wrapper)."""
    for cand in (f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}"):
        if Path(cand).is_file():
            return cand
    return shutil.which(name)


def find_fluidsynth() -> str:
    """The installed FluidSynth, if it can sound like the browser's."""
    needed = ".".join(map(str, OLDEST_FLUIDSYNTH))
    tool = find_tool("fluidsynth")
    if not tool:
        sys.exit(f"❌ Audio needs FluidSynth {needed} or newer (brew install fluidsynth).")
    said = subprocess.run([tool, "--version"], capture_output=True, text=True).stdout
    version = re.search(r"(\d+)\.(\d+)\.(\d+)", said)
    if version and tuple(map(int, version.groups())) < OLDEST_FLUIDSYNTH:
        sys.exit(f"❌ {tool} is FluidSynth {version[0]}. Audio needs {needed} or newer.")
    return tool


def fluidsynth_options() -> list[str]:
    """The settings, for FluidSynth's command line."""
    return [arg for name, value in SETTINGS.items() for arg in ("-o", f"{name}={value}")]


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def default_font() -> Path:
    """The default SoundFont, downloaded the first time."""
    if not FONT.exists():
        print(f"Downloading {FONT.name} (40 MB)…")
        FONT.parent.mkdir(exist_ok=True)
        partial = FONT.with_suffix(".part")
        with urllib.request.urlopen(FONT_URL + FONT.name) as answer, partial.open("wb") as file:
            shutil.copyfileobj(answer, file)
        partial.rename(FONT)
    if checksum(FONT) != FONT_SHA256:
        sys.exit(f"{FONT} isn't the version this project plays with. Move it away to download that one.")
    return FONT
