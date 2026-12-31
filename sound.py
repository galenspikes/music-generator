# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""What everything plays with: FluidSynth, its settings and the default SoundFont,
and the steps that turn a take into audio: render, normalize, play.

``webapp/shared/sound/settings.json`` has the settings, by FluidSynth's names. The
browser reads the same file, and a test compares the two by their audio.

Its polyphony, 1024 voices, is for the sustain pedal. Held for two minutes over dense
piano chords struck every quarter note, a take keeps about 2,000 voices sounding, each
dying away for half a minute. At FluidSynth's default of 256, the quietest are cut off
and the take differs from one with no limit by -55 dB; at 1024, by -90 dB, and it
renders in three fifths of the time that no limit takes. Without the pedal no song or demo
reaches 50 voices (measured December 31, 2026).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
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

SOUNDFONT_TYPES = (".sf2", ".sf3")

# Older ones lack the reverb the browser has, and play .sf3 files out of balance.
OLDEST_FLUIDSYNTH = (2, 6, 2)

# What normalizing aims for, and the highest peak it leaves.
TARGET_LUFS = -14.0
PEAK_DBTP = -1.0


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


def soundfonts() -> list[str]:
    """The names of the SoundFonts in ``SoundFonts/``, which git ignores."""
    if not SOUNDFONTS_DIR.is_dir():
        return []
    return sorted(p.name for p in SOUNDFONTS_DIR.iterdir() if p.suffix in SOUNDFONT_TYPES)


def _find_font(name: str) -> Path | None:
    """A path, or a name in ``SoundFonts/`` with or without its ending."""
    for candidate in (Path(name), *(SOUNDFONTS_DIR / f"{name}{end}" for end in ("", *SOUNDFONT_TYPES))):
        if candidate.is_file():
            return candidate
    return None


def choose_font(asked: str | None, songs_own: str | None = None) -> tuple[Path, str | None]:
    """The SoundFont to play with, and a warning if the song's own isn't here: the one
    asked for, else the song's, else the default (downloaded the first time)."""
    if asked:
        found = _find_font(asked)
        if not found:
            here = ", ".join(soundfonts()) or "none yet"
            sys.exit(f"❌ There is no SoundFont {asked}. In {SOUNDFONTS_DIR.name}/: {here}.")
        return found, None
    if songs_own:
        found = _find_font(songs_own)
        if found:
            return found, None
        return default_font(), f"the song's soundfont {songs_own} isn't here, using {FONT.name}."
    return default_font(), None


def _run_fluidsynth(*args: str) -> None:
    done = subprocess.run([find_fluidsynth(), "-q", *fluidsynth_options(), *args],
                          capture_output=True, text=True)
    if done.returncode:
        said = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
        sys.exit(f"❌ FluidSynth couldn't play it: {said[-1] if said else f'exit {done.returncode}'}")


def render_wav(midi: str | Path, wav: str | Path, font: str | Path) -> None:
    """The MIDI as a WAV, the way the instrument plays it."""
    _run_fluidsynth("-ni", "-F", str(wav), str(font), str(midi))
    if not Path(wav).is_file():
        sys.exit(f"❌ FluidSynth couldn't play it with {font}.")


def play(midi: str | Path, font: str | Path) -> None:
    """Play the MIDI now, the way the instrument does."""
    _run_fluidsynth("-i", str(font), str(midi))


def find_ffmpeg() -> str:
    tool = find_tool("ffmpeg")
    if not tool:
        sys.exit("❌ Normalizing needs ffmpeg (brew install ffmpeg).")
    return tool


def loudness(wav: str | Path) -> tuple[float, float]:
    """The integrated loudness (LUFS) and true peak (dBTP) of a WAV; both are
    ``-inf`` for silence."""
    report = subprocess.run([find_ffmpeg(), "-hide_banner", "-nostats", "-i", str(wav),
                             "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                            check=True, capture_output=True, text=True).stderr
    measured = json.loads(report[report.rindex("{"):report.rindex("}") + 1])
    return float(measured["input_i"]), float(measured["input_tp"])


def normalize_gain(lufs: float, peak: float) -> float:
    """The one volume change (dB) that brings a piece to :data:`TARGET_LUFS`, or as
    near as its loudest peak allows. The same for every moment of it, so its quiet
    and loud parts keep their distance."""
    if not (math.isfinite(lufs) and math.isfinite(peak)):
        return 0.0  # silence
    return min(TARGET_LUFS - lufs, PEAK_DBTP - peak)


def change_volume(wav: str | Path, db: float) -> None:
    """Make a WAV ``db`` louder (or quieter), in place."""
    wav = Path(wav)
    changed = wav.with_name(f".{wav.name}")
    subprocess.run([find_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav),
                    "-af", f"volume={db:.2f}dB", str(changed)], check=True)
    os.replace(changed, wav)
