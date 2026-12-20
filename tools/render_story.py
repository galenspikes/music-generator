#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Render the home page's music to MIDI (site/assets/midi), which is committed.

Run via ``make story`` (``python -m tools.render_story``), or with names to render
only those. The page's player turns the MIDI into sound, so there's no audio step.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORY_DIR = ROOT / "site" / "assets" / "midi"
SEED = 7

# Each stop goes further from home than the one before.
_CHORDS = ["--keys", "C::maj7, A::min9, D::min7, G::13", "--chord-length", "w"]
_DRUMS = [*_CHORDS, "--perc-main", "eb,eg,ec,eg,ebg,eg,ec,eg"]
_INTERRUPTED = [*_DRUMS, "--perc-fill-rate", "0.5", "--perc-interrupters",
                "sc,sc,sc,sc,eb,ec,ebg,eg,qc", "eb,ei,ec,sb,sb,ss,ss,st,su,ec,ei"]
STORY: dict[str, list[str]] = {
    "story_home": ["--seconds", "12"],
    "story_chords": [*_CHORDS, "--seconds", "16"],
    "story_drums": [*_DRUMS, "--bass-style", "octaves", "--seconds", "16"],
    "story_interrupters": [*_INTERRUPTED, "--bass-style", "octaves", "--seconds", "32"],
    "story_voices": [*_INTERRUPTED, "--bass-style", "walking", "--satb-style", "counterpoint",
                     "--swing", "0.3", "--seconds", "32"],
}


def render(name: str) -> None:
    takes = ROOT / "output" / "midi" / f"_{name}"
    subprocess.run([sys.executable, str(ROOT / "music_generator.py"), *STORY[name],
                    "--no-play", "--seed", str(SEED), "--out", takes.name],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    newest = max(takes.glob("*.mid"), key=lambda take: take.stat().st_mtime)
    shutil.copyfile(newest, STORY_DIR / f"{name}.mid")
    print(f"OK {name}")


if __name__ == "__main__":
    for wanted in sys.argv[1:] or STORY:
        render(wanted)
