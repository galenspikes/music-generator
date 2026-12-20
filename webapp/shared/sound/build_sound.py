# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Put what the apps play through into OUT_DIR/sound: FluidSynth for the browser,
the worker that runs it, its settings, and the default SoundFont.

Usage, from webapp/frontend: python3 ../shared/sound/build_sound.py OUT_DIR
"""

import base64
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from sound import default_font  # noqa: E402

# FluidSynth 2.4.6 makes every compressed sample of an .sf3 as loud as it can be, so
# some instruments come out up to 6 dB too loud. 2.6.2 fixed that, but there is no
# browser build of it. The level it divides a sample by is `peak * 32768/32767`; this
# makes it `max(peak, 1)`, which leaves every sample alone that isn't over full scale.
F64_CONST, F64_MUL, F64_MAX = b"\x44", b"\xa2", b"\xa5"
LOUDER = F64_CONST + struct.pack("<d", 32768 / 32767) + F64_MUL
AS_IT_IS = F64_CONST + struct.pack("<d", 1) + F64_MAX
NOTICE = ("// FluidSynth 2.4.6, LGPL-2.1, from js-synthesizer 1.13.0. Changed by\n"
          "// webapp/shared/sound/build_sound.py: .sf3 samples keep their own level.\n")


def fixed_fluidsynth(source: str) -> str:
    """The library's JavaScript, which has the WebAssembly in it, with the fix."""
    found = re.search(r"(?<=data:application/octet-stream;base64,)[A-Za-z0-9+/=]{100,}", source)
    wasm = base64.b64decode(found[0]) if found else b""
    if wasm.count(LOUDER) != 1:
        sys.exit("This isn't the FluidSynth that build_sound.py fixes. Does a newer one still need it?")
    fixed = base64.b64encode(wasm.replace(LOUDER, AS_IT_IS)).decode()
    return NOTICE + source[:found.start()] + fixed + source[found.end():]


def main() -> None:
    out = Path(sys.argv[1]) / "sound"
    out.mkdir(parents=True, exist_ok=True)
    package = Path("node_modules/js-synthesizer/externals")  # for the FluidSynth it comes with
    library = (package / "libfluidsynth-2.4.6-with-libsndfile.js").read_text(encoding="utf-8")
    (out / "libfluidsynth.js").write_text(fixed_fluidsynth(library), encoding="utf-8")
    for source in (HERE / "synth-worker.js", HERE / "settings.json",
                   HERE / "LICENSE.MuseScore_General.md",
                   package / "LICENSE.fluidsynth.txt", default_font()):
        shutil.copyfile(source, out / source.name)


if __name__ == "__main__":
    main()
