# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Put what the apps play through into OUT_DIR/sound: FluidSynth for the browser,
the worker that runs it, and the default SoundFont.

The SoundFont (40 MB) is downloaded once into SoundFonts/, which git ignores.

Usage, from webapp/frontend: python3 ../shared/sound/build_sound.py OUT_DIR
"""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FONT = REPO / "SoundFonts" / "MuseScore_General.sf3"
FONT_URL = "https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/"
FONT_SHA256 = "5b85b6c2c61d10b2b91cddd41efcce7b25cd31c8271d511c73afafbef20b6fa3"


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def default_font() -> Path:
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


def main() -> None:
    out = Path(sys.argv[1]) / "sound"
    out.mkdir(parents=True, exist_ok=True)
    package = Path("node_modules/js-synthesizer")  # for the FluidSynth it comes with
    for source, name in [
        (HERE / "synth-worker.js", "synth-worker.js"),
        (package / "externals/libfluidsynth-2.4.6-with-libsndfile.js", "libfluidsynth.js"),
        (package / "externals/LICENSE.fluidsynth.txt", "LICENSE.fluidsynth.txt"),
        (HERE / "LICENSE.MuseScore_General.md", "LICENSE.MuseScore_General.md"),
        (default_font(), FONT.name),
    ]:
        shutil.copyfile(source, out / name)


if __name__ == "__main__":
    main()
