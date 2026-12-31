"""The ground state: what the engine plays when nothing else is asked for.

The home that music deviates from (see docs/explanation/stasis-and-function.md):
one chord, held at a straight eighth-note pulse on an e-piano at 120 bpm, voiced
once and left alone, with the bass on its root, and no drums or fills. Every
deviation control at zero gives exactly this.

This is the one place the home is defined. The CLI's flag defaults, the song
format's engine defaults and the percussion fallback all read it, so the web
instrument opens here, and its "reset" lands here too.
"""

from dataclasses import dataclass

__all__ = ["GroundState", "HOME", "STARTER_CHART", "new_groove", "blank_song"]


@dataclass(frozen=True)
class GroundState:
    """The home, in the engine's parameter names (the CLI's flag names)."""
    keys: str = "C::maj7"            # the chord held when no chart is given
    instrument: str = "epiano"
    bpm: int = 120
    chord_len: str = "e"             # the pulse: straight eighths
    voicing: str = "satb"
    satb_style: str = "static"       # voiced once, not re-voiced every hit
    bass_style: str = "follow"       # the bass sounds the chord's root
    perc_main: str = ""              # no drums
    perc_interrupters: tuple[str, ...] = ()   # no drum fills
    perc_fill_rate: float = 0.0
    chord_fill_rate: float = 0.0
    pedal: str = "off"               # no sustain pedal: each note stops when it ends


HOME = GroundState()


# --- where something new starts ------------------------------------------------------
# Not the home: the web instrument starts something new already away from it, so there
# is something to change. Settings a start doesn't name stay at home.

STARTER_CHART = "C::maj7, A::min9, D::min7, G::13"


def new_groove() -> dict:
    """What "+ New" opens: a groove on the starter chart, with drums, in the
    engine's setting names."""
    return {
        "keys": STARTER_CHART,
        "seconds": 16,
        "chord_len": "q",
        "bass_style": "root",
        "perc_main": "qb, eg, qc, eg",
        "perc_interrupters": ["qb,er,qc,er"],
        "perc_fill_rate": 0.2,
    }


def blank_song() -> dict:
    """What the Song editor starts from with no song loaded: a song document
    (docs/reference/song-format.md), one section on the starter chart."""
    return {
        "title": "Untitled song",
        "tempo": HOME.bpm,
        "defaults": {"key": "C", "mode": "major", "instrument": HOME.instrument,
                     "satb": "arpeggio", "chord_length": "h"},
        "sections": [{"name": "A", "repeat": 2, "keys": STARTER_CHART}],
    }
