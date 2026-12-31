# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Notes, keys and voices: the base layer every other engine module stands on.

Note names and pitch classes, key-name parsing, token durations, the
:class:`ChordDef` value a chord token parses to, and the four SATB voices
(order, ranges, MIDI channels) with the helpers that keep a note in a
voice's register. Depends only on :mod:`musicgen.errors`.
"""
from dataclasses import dataclass

from musicgen.errors import EmptyTokenError, InvalidKeyError


@dataclass(frozen=True)
class ChordDef:
    root_pc: int
    pcs: tuple[int, ...]
    bass_pc: int | None = None
    label: str | None = None
    # The recipe's semitones above the root, as written (``so_what`` stacks
    # fourths); dense voicing stacks them. Empty for a chord family's chords.
    stack: tuple[int, ...] = ()


# Channel constants
CHORD_CH = 0
DRUM_CH = 9  # GM percussion = channel 10
LEAD_CH = 4  # optional lead/hook voice (SATB stems occupy 0-3)
# A song's melodic layers, one channel each, in the order the song lists them: every
# channel the voices, the lead and the drums leave free.
LAYER_CHANNELS = (5, 6, 7, 8, 10, 11, 12, 13, 14, 15)

BASS_RANGE = (28, 55)  # E1–G3  (keeps foundation deep but not muddy)
TENOR_RANGE = (43, 67)  # G2–G4  (gives strong mid-low movement)
ALTO_RANGE = (50, 76)  # D3–E5  (bridges mid to high)
SOP_RANGE = (60, 91)  # C4–G6  (lets top voice soar and scream)

VOICE_ORDER = ("soprano", "alto", "tenor", "bass")

# What a mix sets: the four voices, the lead and the drums, each with these sends,
# and the MIDI control change each send is.
MIX_PARTS = (*VOICE_ORDER, "lead", "drums")
MIX_CONTROLS = {"vol": 7, "pan": 10, "reverb": 91, "chorus": 93}
# The sustain pedal (CC64), on the voices' channels: off; held for a whole section;
# or lifted at each chord and pressed again just after it.
SUSTAIN = 64
PEDALS = ("off", "held", "change")
# Where a part's volume starts (CC7): the voices and the lead, and the drums.
VOICE_VOLUME = 96
DRUM_VOLUME = 118

VOICE_RANGE_MAP = {
    "soprano": SOP_RANGE,
    "alto": ALTO_RANGE,
    "tenor": TENOR_RANGE,
    "bass": BASS_RANGE,
}

# -------- Key parsing --------
# What a key or chord root may be, for the error a wrong one raises.
ROOT_HELP = ("a root is a note from A to G, with b or # if it needs one, and m for minor, "
             "like Bb or F#m.")

NOTE_TO_PC = {
    "C": 0,
    "B#": 0,
    "C#": 1,
    "Db": 1,
    "D": 2,
    "D#": 3,
    "Eb": 3,
    "E": 4,
    "Fb": 4,
    "F": 5,
    "E#": 5,
    "F#": 6,
    "Gb": 6,
    "G": 7,
    "G#": 8,
    "Ab": 8,
    "A": 9,
    "A#": 10,
    "Bb": 10,
    "B": 11,
    "Cb": 11,
}

DUR_MAP = {"w": 4.0, "h": 2.0, "q": 1.0, "e": 0.5, "s": 0.25, "t": 0.125}


def parse_key_name(kname: str) -> tuple[int, bool]:
    """
    Parse a key token like 'C', 'Eb', 'F#', 'Gm', 'Bbm', 'F#m'.
    Returns (pitch_class, is_minor).
    Raises ValueError on bad input.
    """
    s = kname.strip()
    if not s:
        raise EmptyTokenError("Empty key name")
    is_minor = s.endswith("m")
    core = s[:-1] if is_minor else s
    core = core.replace("♭", "b").replace("♯", "#")
    if core not in NOTE_TO_PC:
        raise InvalidKeyError(f"Bad key '{kname}': {ROOT_HELP}")
    return NOTE_TO_PC[core], is_minor


def clamp_to_range(n: int, lo: int, hi: int) -> int:
    while n < lo:
        n += 12
    while n > hi:
        n -= 12
    return n


def nearest_in_register(target: int, lo: int, hi: int) -> int:
    """``target``'s pitch class, in the octave inside [lo, hi] nearest ``target``.

    Only when the register is too narrow to hold that pitch class at all does
    the result fall outside it (as close to it as the pitch class allows).
    """
    c = clamp_to_range(target, lo, hi)
    candidates = [c, c + 12, c - 12]
    return min(candidates, key=lambda x: (max(lo - x, x - hi, 0), abs(x - target)))


def pc(name: str) -> int:
    return NOTE_TO_PC[name]

