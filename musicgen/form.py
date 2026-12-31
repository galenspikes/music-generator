# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Form as a rule: a song's ``form``, written out as the sections one take plays.

A form is a list of entries, each one of:

- a block's name;
- ``{name: settings}``: that block with ``settings`` laid over it. ``times`` among them
  plays it that many times in a row: a number, or a range ``"2:6"`` drawn each take;
- ``{choose: [entries]}``: one of them, drawn each take; ``{choose: {name: weight}}``
  draws a block, each as likely as its weight;
- ``{shuffle: [entries]}``: each of them once, in an order drawn each take;
- ``{walk: {from: a, moves: {a: [b, c], ...}, steps: 24}}``: block to block, each move
  drawn from the block's list (or ``{name: weight}``). ``steps`` counts the blocks it
  plays, the first included; ``until: {seconds: N}`` walks until N seconds have played,
  the last block whole.

Entries nest: ``choose`` and ``shuffle`` take entries, so a ``choose`` among blocks
with ``times`` or a ``shuffle`` inside a written form reads as it says.

A layer's ``steps`` are written out the same way, from its ``cells``: there an entry
can also be a step written in place, which ``inline`` recognises, with ``times`` among
its settings.

Everything is drawn from the random source given (a stream of the form's own, made
from the seed), so the same seed gives the same form. A form that draws nothing uses
no draws at all. :mod:`musicgen.song_schema` checks a form before it gets here.
"""
from __future__ import annotations

import copy
import random
from collections.abc import Callable

RULES = ("choose", "shuffle", "walk")
MAX_WALK = 9999  # blocks a walk plays at most, whatever its end says


def times_range(times: object) -> tuple[int, int]:
    """How many times an occurrence plays, as ``(fewest, most)``: ``3`` → ``(3, 3)``,
    ``"2:6"`` → ``(2, 6)``. The song's check has made it whole and in order."""
    if isinstance(times, str) and ":" in times:
        low, high = sorted(max(1, int(float(end))) for end in times.split(":", 1))
        return low, high
    return (max(1, int(float(times))),) * 2


def draws(form: object) -> bool:
    """Whether ``form`` draws anything, so that each take can play a different one: a
    ``choose``, ``shuffle`` or ``walk``, or a ``times`` that is a range."""
    if isinstance(form, list):
        return any(draws(entry) for entry in form)
    if not isinstance(form, dict):
        return False
    if len(form) != 1 or "times" in form:  # a layer's step written in place
        low, high = times_range(form.get("times", 1))
        return low != high
    (name, value), = form.items()
    if name in RULES:
        return True
    times = (value or {}).get("times", 1) if isinstance(value, dict) else 1
    low, high = times_range(times)
    return low != high


class _Writer:
    """Writes entries out as sections, naming each occurrence of a block after it
    (``verse``, ``verse-2``, ...)."""

    def __init__(self, blocks: dict, rng: random.Random,
                 lay_over: Callable[[dict, dict | None], dict],
                 seconds_of: Callable[[str], float] | None,
                 inline: Callable[[dict], bool] | None = None):
        self.blocks, self.rng, self.lay_over, self.seconds_of = blocks, rng, lay_over, seconds_of
        self.inline = inline
        self.counts: dict[str, int] = {}

    def occurrence(self, name: str, settings: dict | None) -> dict:
        sec = copy.deepcopy(self.blocks[name])
        if settings:
            sec = self.lay_over(sec, settings)
        self.counts[name] = self.counts.get(name, 0) + 1
        n = self.counts[name]
        sec.setdefault("name", name if n == 1 else f"{name}-{n}")
        return sec

    def entry(self, entry: object) -> list[dict]:
        if isinstance(entry, str):
            return [self.occurrence(entry, None)]
        if self.inline and self.inline(entry):  # a step written in place
            step = copy.deepcopy(entry)
            return [copy.deepcopy(step) for _ in range(self.count(step.pop("times", 1)))]
        (name, value), = entry.items()
        if name == "choose":
            return self.entry(self.pick(value))
        if name == "shuffle":
            order = list(value)
            self.rng.shuffle(order)
            return [sec for item in order for sec in self.entry(item)]
        if name == "walk":
            return self.walk(value)
        settings = dict(value or {})
        return [self.occurrence(name, settings) for _ in range(self.count(settings.pop("times", 1)))]

    def count(self, times: object) -> int:
        low, high = times_range(times)
        return low if low == high else self.rng.randint(low, high)

    def pick(self, among: list | dict) -> object:
        if isinstance(among, dict):  # {name: weight}
            names = list(among)
            return self.rng.choices(names, weights=[float(among[n]) for n in names])[0]
        return self.rng.choice(among)

    def walk(self, walk: dict) -> list[dict]:
        at, moves = walk["from"], walk["moves"]
        steps = walk.get("steps")
        until = (walk.get("until") or {}).get("seconds")
        played: list[dict] = []
        elapsed = 0.0
        while len(played) < MAX_WALK:
            sec = self.occurrence(at, None)
            played.append(sec)
            if until is not None and self.seconds_of:
                elapsed += self.seconds_of(at)
            if (steps is not None and len(played) >= steps) or (until is not None and elapsed >= until):
                break
            at = self.pick(moves[at])
        return played


def written_in_place(cells: dict) -> Callable[[object], bool]:
    """Which of a layer's step entries (checked already) are steps written in place:
    every one that isn't a rule or a cell."""
    named = (*RULES, *cells)
    return lambda entry: isinstance(entry, dict) and not (len(entry) == 1 and next(iter(entry)) in named)


def occurrences(form: object):
    """Every ``{name: settings}`` in ``form``, however deep, as ``(name, settings)``:
    the dicts themselves, to change in place."""
    if isinstance(form, list):
        for entry in form:
            yield from occurrences(entry)
    elif isinstance(form, dict) and len(form) == 1:
        (name, value), = form.items()
        if name in ("choose", "shuffle"):
            yield from occurrences(value if isinstance(value, list) else [])
        elif name not in RULES and isinstance(value, dict):
            yield name, value


def write_out(form: list, blocks: dict, rng: random.Random,
              lay_over: Callable[[dict, dict | None], dict],
              seconds_of: Callable[[str], float] | None = None,
              inline: Callable[[dict], bool] | None = None) -> list[dict]:
    """``form`` as the sections it plays this time: each block's settings, with an
    occurrence's laid over them (``lay_over``) and a ``name``. ``seconds_of`` says how
    long a block lasts, for a walk that ends ``until`` a number of seconds. ``inline``
    says which entries are a layer's steps written in place."""
    writer = _Writer(blocks, rng, lay_over, seconds_of, inline)
    return [sec for entry in form for sec in writer.entry(entry)]
