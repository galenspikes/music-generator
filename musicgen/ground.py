"""The ground state: what the engine plays when nothing else is asked for.

The home that music deviates from (see docs/explanation/stasis-and-function.md):
one chord, held at a straight eighth-note pulse on an e-piano at 120 bpm, voiced
once and left alone, with the bass on its root, and no drums or fills. Every
deviation control at zero gives exactly this.

This is the one place the home is defined. The CLI's flag defaults, the song
format's engine defaults and the percussion fallback all read it, so the web
instrument's "reset" lands here too. Demos and the web app's first-load patch are
presets: they set what they want on top of the home.
"""

from dataclasses import dataclass

__all__ = ["GroundState", "HOME"]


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


HOME = GroundState()
