# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Numbers that move: a section's setting written as a path, ``"start:end"``, plays
as a straight line from ``start`` at the section's first beat to ``end`` at its last.

A setting that moves is a :class:`Ramp`; one that doesn't is a plain number. The
code that uses a setting reads it with :func:`at`, at the beat it uses it, so a
plain number plays exactly as it always has.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Union

__all__ = ["Ramp", "Scaled", "Value", "at", "ends", "highest", "is_fraction", "is_path", "number"]


@dataclass(frozen=True)
class Ramp:
    """``start`` at beat 0, ``end`` at beat ``beats``, in a straight line between,
    and held at either end outside them."""
    start: float
    end: float
    beats: float

    def at(self, beat: float) -> float:
        if self.beats <= 0.0:
            return self.start
        share = min(1.0, max(0.0, beat / self.beats))
        return self.start + (self.end - self.start) * share


@dataclass(frozen=True)
class Scaled:
    """``value`` times ``by``, kept between ``low`` and ``high``: a fill rate under a
    moving intensity, say."""
    value: "Value"
    by: "Value"
    low: float = 0.0
    high: float = 1.0

    def at(self, beat: float) -> float:
        return max(self.low, min(self.high, at(self.value, beat) * at(self.by, beat)))


Value = Union[float, Ramp, Scaled]


def at(value: Value, beat: float) -> float:
    """``value`` at ``beat`` (in beats from its section's start)."""
    return value if isinstance(value, (int, float)) else value.at(beat)


def is_path(value: object) -> bool:
    """Whether a song file's value is written as a path: text with one colon."""
    return isinstance(value, str) and value.count(":") == 1


def ends(value: object) -> tuple[str, str]:
    """A path's two ends, as written: ``"72:92"`` → ``("72", "92")``."""
    start, end = str(value).split(":")
    return start.strip(), end.strip()


def is_fraction(value: object) -> bool:
    """Whether a song file's value is a fraction of a beat, like ``"2/3"``."""
    if not isinstance(value, str) or value.count("/") != 1:
        return False
    top, bottom = (part.strip() for part in value.split("/"))
    return top.isdigit() and bottom.isdigit() and int(bottom) > 0


def number(value: object) -> float:
    """A song file's number as written: ``0.5``, ``"0.5"``, or a fraction ``"2/3"``."""
    return float(Fraction(value.replace(" ", ""))) if is_fraction(value) else float(value)


def highest(value: object) -> float:
    """The most a setting reaches: a path's higher end, or the number itself (``None``
    is 0)."""
    return max(number(end) for end in ends(value)) if is_path(value) else number(value or 0.0)
