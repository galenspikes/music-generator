# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Processes: a section's material, changed each time it comes round.

A process acts on one material, a list of items: a melody's notes, the chord chart's
chords, or the main drum pattern's slots (rests count as items). Each pass plays a
figure made from it:

- ``add``: the first ``from`` items, then ``step`` more each pass until it's whole.
  With ``back``, it takes them away again, ``step`` at a time, to where it started.
- ``subtract``: ``add`` the other way round: whole, then ``step`` fewer each pass
  down to ``from`` (and with ``back``, up to whole again).
- ``rotate``: starting ``step`` items later each pass, the start wrapping round,
  until the figure is back where it started.

Each pass plays its figure ``times`` times round, or lasts ``beats``. One run is
the passes above; past it, ``rotate`` carries on round and the others hold their last
figure. :mod:`musicgen.song_schema` checks a process before it gets here.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import TypeVar

KINDS = ("add", "subtract", "rotate")
MATERIALS = ("melody", "keys", "drums")

T = TypeVar("T")
_EPS = 1e-9


@dataclass(frozen=True)
class Process:
    on: str                       # one of MATERIALS
    kind: str                     # one of KINDS
    start: int = 1                # ``from``: where add starts and subtract ends
    step: int = 1
    back: bool = False
    times: int = 1                # each pass plays its figure this many times round
    beats: float | None = None    # or lasts this many beats

    @classmethod
    def read(cls, settings: dict) -> Process:
        """A song file's ``process: {on, kind, from, step, back, times, beats}``."""
        beats = settings.get("beats")
        return cls(on=str(settings["on"]), kind=str(settings["kind"]),
                   start=int(settings.get("from", 1)), step=int(settings.get("step", 1)),
                   back=bool(settings.get("back", False)), times=int(settings.get("times", 1)),
                   beats=float(beats) if beats is not None else None)


def shapes(process: Process, whole: int) -> list[tuple[int, int]]:
    """One run of the process on ``whole`` items, as ``(offset, count)`` for each
    pass: the figure is the items from ``offset`` on, wrapping round, ``count`` of
    them."""
    if whole <= 0:
        return []
    if process.kind == "rotate":
        turns = whole // math.gcd(whole, process.step)
        return [(k * process.step % whole, whole) for k in range(turns)]
    up = [*range(min(max(1, process.start), whole), whole, process.step), whole]
    counts = up if process.kind == "add" else up[::-1]
    if process.back:
        counts = counts + counts[-2::-1]
    return [(0, count) for count in counts]


def figure(items: Sequence[T], shape: tuple[int, int]) -> list[T]:
    """The items one pass plays."""
    offset, count = shape
    return [*items[offset:], *items[:offset]][:count]


def figures(process: Process, items: Sequence[T]) -> Iterator[list[T]]:
    """Each pass's figure, without end: one run, then ``rotate`` carries on round
    and the others hold their last."""
    run = shapes(process, len(items))
    if not run:
        return
    yield from (figure(items, shape) for shape in run)
    tail = itertools.cycle(run) if process.kind == "rotate" else itertools.repeat(run[-1])
    yield from (figure(items, shape) for shape in tail)


def run_length(process: Process, items: Sequence) -> int:
    """How many passes one run takes."""
    return len(shapes(process, len(items)))


def timeline(process: Process, items: Sequence[T], beats_of: Callable[[list[T]], float],
             total: float | None = None) -> list[tuple[float, float, list[T]]]:
    """``(from, to, figure)`` for each pass, in beats from the start: one run, or
    passes until ``total`` beats, the last cut there. ``beats_of`` says how long a
    figure lasts, played once round."""
    out: list[tuple[float, float, list[T]]] = []
    when = 0.0
    passes = figures(process, items)
    if total is None:
        passes = itertools.islice(passes, run_length(process, items))
    for shown in passes:
        if total is not None and when >= total - _EPS:
            break
        lasts = process.beats if process.beats is not None else process.times * beats_of(shown)
        if lasts <= _EPS:
            break
        end = when + lasts if total is None else min(when + lasts, total)
        out.append((when, end, shown))
        when = end
    return out
