# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Drum timelines: unrolling parsed percussion patterns over a piece.

Owns :class:`PercStage` / :class:`PercPlan`, the timeline builders (flat,
with-fills, staged), the timeline transforms (pocket, ghost notes, kick
onsets), and :func:`plan_percussion` which parses a section's ``perc``
settings into a :class:`PercPlan`. Depends on the other two percussion
layers (:mod:`~musicgen.percussion.tokens`, :mod:`~musicgen.percussion.drum_map`).
"""
import json
import math
import random
from dataclasses import dataclass, replace
from pathlib import Path

from musicgen.ground import HOME
from musicgen.percussion.drum_map import DEFAULT_PERC_LIB, get_drum_map
from musicgen.percussion.tokens import PercHit, parse_many_patterns, parse_pattern

__all__ = [
    "PercStage",
    "PercPlan",
    "choose_perc_pattern",
    "build_drum_timeline_from_main",
    "build_drum_timeline_with_fills",
    "build_drum_segment",
    "build_drum_timeline_stages",
    "library_grooves",
    "plan_percussion",
    "KICK_NOTES",
    "kick_onsets",
    "add_ghost_notes",
    "apply_pocket",
]

Pattern = list[tuple[float, list[PercHit]]]  # a parsed pattern: (beats, hits) each


@dataclass(frozen=True)
class PercStage:
    beats: float
    main: Pattern
    fills: tuple[Pattern, ...] | None = None


@dataclass
class PercPlan:
    main: Pattern
    interrupters: list[Pattern]
    stages: list[PercStage] | None
    fill_curve: tuple[float, float] | None


def choose_perc_pattern(main, interrupters, fill_rate, rng=None):
    """
    Returns either the main percussion pattern or a fill interrupter
    depending on fill_rate probability. ``rng`` is any random.Random-like
    source (defaults to the global ``random`` module).
    """
    r = rng or random
    if interrupters and fill_rate > 0.0 and r.random() < fill_rate:
        return r.choice(interrupters)
    return main


def build_drum_timeline_from_main(
        main_pat: list[tuple[float, list[PercHit]]],
        beats_total: float
        ) -> list[tuple[float, float, list[PercHit]]]:
    """
    Repeat 'main_pat' verbatim until 'beats_total' is reached.
    Returns list of (when_beats, duration_beats, hits_set).
    """
    return build_drum_segment(0.0, beats_total, main_pat, None, 0.0)


def build_drum_timeline_with_fills(
        main_pat: list[tuple[float, list[PercHit]]],
        intr_pats: list[list[tuple[float, list[PercHit]]]] | None,
        beats_total: float,
        fill_rate: float,
        rng=None) -> list[tuple[float, float, list[PercHit]]]:
    """
    Bar-less unroll: each iteration chooses either main or a fill motif
    based on fill_rate. If intr_pats is None or fill_rate==0, falls back to main only.
    """
    return build_drum_segment(0.0, beats_total, main_pat, intr_pats, fill_rate,
                              rng=rng)


def build_drum_segment(start_beats: float,
                       duration: float,
                       main_pat: list[tuple[float, list[PercHit]]],
                       intr_pats: list[list[tuple[float, list[PercHit]]]] | None,
                       fill_rate: float,
                       rng=None) -> list[tuple[float, float, list[PercHit]]]:
    """Unroll a single percussion segment starting at start_beats."""
    if not main_pat or duration <= 0.0:
        return []
    out: list[tuple[float, float, list[PercHit]]] = []
    local = 0.0
    while local < duration:
        pattern = choose_perc_pattern(main_pat, intr_pats, fill_rate, rng=rng)
        for beats, hits in pattern:
            if local >= duration:
                break
            dur = min(beats, max(0.0, duration - local))
            if dur <= 0.0:
                break
            out.append((start_beats + local, dur, hits))
            local += dur
    return out


def build_drum_timeline_stages(
        stages: list[PercStage],
        beats_total: float,
        fallback_main: list[tuple[float, list[PercHit]]],
        fallback_intr: list[list[tuple[float, list[PercHit]]]] | None,
        base_fill_rate: float,
        fill_curve: tuple[float, float] | None,
        rng=None) -> list[tuple[float, float, list[PercHit]]]:
    """Build a drum timeline from a sequence of :class:`PercStage` sections.

    Each stage plays its own main pattern (falling back to ``fallback_main``
    if it has none) and its own fills (falling back to ``fallback_intr``)
    for ``stage.beats`` beats. Stages cycle until ``beats_total`` is filled;
    a stage extending past the end is truncated. The per-stage fill rate is
    the stage's own value when set, else ``base_fill_rate`` — unless
    ``fill_curve=(start, end)`` is given, which ramps the rate linearly
    across the declared stage span instead.

    Returns ``[(when_beats, dur_beats, hits), …]`` ready for
    ``MidiOut.drums_block``.
    """
    if beats_total <= 0.0 or not stages:
        return []

    out: list[tuple[float, float, list[PercHit]]] = []
    total_stage_beats = sum(stage.beats for stage in stages)
    pos = 0.0

    for stage in stages:
        if pos >= beats_total:
            break
        segment_len = min(stage.beats, max(0.0, beats_total - pos))
        if segment_len <= 0.0:
            pos += stage.beats
            continue
        if fill_curve and total_stage_beats > 0:
            start_val, end_val = fill_curve
            frac = max(0.0, min(1.0, pos / total_stage_beats))
            stage_fill = start_val + (end_val - start_val) * frac
        else:
            stage_fill = base_fill_rate
        stage_fill = max(0.0, min(1.0, stage_fill))
        stage_fills = list(stage.fills) if stage.fills else fallback_intr
        out.extend(
            build_drum_segment(pos, segment_len, stage.main, stage_fills,
                               stage_fill, rng=rng))
        pos += stage.beats

    if pos < beats_total and fallback_main:
        remainder = beats_total - pos
        out.extend(
            build_drum_segment(pos, remainder, fallback_main, fallback_intr,
                               base_fill_rate, rng=rng))

    return out


# Acoustic Bass Drum / Bass Drum 1 — the default drum map's "a"/"b" (see
# FALLBACK_DRUM_MAP). The anchor notes for a bass line "locked to the kick".
KICK_NOTES = (35, 36)


def kick_onsets(drum_tl: list[tuple[float, float, list[PercHit]]],
                kick_notes: tuple[int, ...] = KICK_NOTES) -> list[float]:
    """Onset times (beats) of kick-drum hits in a drum timeline.

    The anchor points for a bass line "locked to the kick" — see
    :func:`voicing.build_bass_line`'s ``kick_times``.
    """
    return [when for when, _dur, hits in drum_tl
            if any(h.note in kick_notes for h in hits)]


def apply_pocket(drum_tl: list[tuple[float, float, list[PercHit]]],
                 offsets: dict[int, float]
                 ) -> list[tuple[float, float, list[PercHit]]]:
    """Lay selected drums back in the pocket: set ``timing_offset`` on every
    hit whose note is in ``offsets`` ({midi_note: delay_beats}) — e.g. delay
    all snares by 0.03 beats without editing the pattern's tokens. Hits that
    already carry an explicit ``[to..]`` offset keep it (the authored token
    wins over the blanket transform). A no-op for empty ``offsets``.
    """
    if not offsets or not drum_tl:
        return drum_tl
    out: list[tuple[float, float, list[PercHit]]] = []
    for when, dur, hits in drum_tl:
        new_hits = [
            replace(h, timing_offset=offsets[h.note])
            if h.note in offsets and h.timing_offset == 0.0 else h
            for h in hits
        ]
        out.append((when, dur, new_hits))
    return out


GHOST_STEP = 0.25  # ghost notes land on 16ths


def add_ghost_notes(
        drum_tl: list[tuple[float, float, list[PercHit]]],
        rate: float = 0.0,
        note: int = 38,
        vel_offset: int = -40,
        rng=None
        ) -> list[tuple[float, float, list[PercHit]]]:
    """Put low-velocity ghost hits on the empty 16ths of a drum timeline, each
    independently at probability ``rate``. A 16th is empty when no hit starts
    in it, whether the pattern writes it as a rest or as the rest of a longer
    hit. The step a ghost falls in is cut short there, so the steps still
    follow on from each other. A no-op at ``rate<=0``.

    >>> kick = [PercHit(note=36)]
    >>> [(when, dur, [h.note for h in hits]) for when, dur, hits
    ...  in add_ghost_notes([(0.0, 0.5, kick), (0.5, 0.25, [])], rate=1.0)]
    [(0.0, 0.25, [36]), (0.25, 0.25, [38]), (0.5, 0.25, [38])]
    """
    if rate <= 0.0 or not drum_tl:
        return drum_tl
    r = rng or random
    struck = {math.floor(when / GHOST_STEP + 1e-9) for when, _dur, hits in drum_tl if hits}
    out: list[tuple[float, float, list[PercHit]]] = []
    for when, dur, hits in drum_tl:
        end = when + dur
        ghosts = []
        for slot in range(math.ceil(when / GHOST_STEP - 1e-9),
                          math.ceil(end / GHOST_STEP - 1e-9)):
            if slot not in struck and r.random() < rate:
                ghosts.append(slot * GHOST_STEP)
        pos = when
        for ghost in ghosts:
            if ghost > pos:
                out.append((pos, ghost - pos, hits))
                hits = []
            pos = min(ghost + GHOST_STEP, end)
            out.append((ghost, pos - ghost, [PercHit(note=note, vel_offset=vel_offset)]))
        if pos < end:
            out.append((pos, end - pos, hits if pos == when else []))
    return out


def library_grooves(library: str | Path | None = None) -> dict[str, dict]:
    """The grooves in a percussion library (a JSON file; default: the bundled
    one), by name: each has its ``main`` patterns and ``interrupters``."""
    path = Path(library or DEFAULT_PERC_LIB)
    return json.loads(path.read_text(encoding="utf-8")).get("groups", {})


def plan_percussion(perc: dict, drum_map: dict[str, int] | None = None,
                    library: str | Path | None = None) -> PercPlan:
    """The patterns a section's ``perc`` settings ask for, parsed.

    - ``main`` and ``interrupters``: patterns, as tokens. Unset means the ground
      state's: no drums, no fills.
    - ``main_key``: a groove in the percussion library that takes main's place
      and adds its fills. ``interrupter_keys``: grooves that only add their fills.
    - ``stages``: ``beats:groove|fill|...`` each, where ``@name`` is a library
      groove. ``fill_curve``: ``start:end``, the fill rate across them.

    ``library`` is the groove library's JSON file (default: the bundled one).
    ``drum_map`` may be injected (the concurrency-safe path); otherwise the
    process-global active map is used.
    """
    drum_map = drum_map or get_drum_map()
    stages = perc.get("stages") or []
    main_key, fill_keys = perc.get("main_key"), perc.get("interrupter_keys") or []
    by_name = main_key or fill_keys or any("@" in stage for stage in stages)
    groups = library_grooves(library) if by_name else {}

    def groove(key: str) -> tuple[Pattern | None, list[Pattern]]:
        """A library groove's main pattern and its fills."""
        group = groups.get(key) or {}
        mains = parse_many_patterns(group.get("main", [])[:1], drum_map)
        return (mains[0] if mains else None,
                parse_many_patterns(group.get("interrupters", []), drum_map))

    def stage(text: str) -> PercStage:
        if ":" not in text:
            raise ValueError(f"Percussion stage must be 'beats:pattern': '{text}'")
        beats_part, payload = text.split(":", 1)
        try:
            beats = float(beats_part.strip())
        except ValueError as exc:
            raise ValueError(f"Bad perc stage length in '{text}'") from exc
        if beats <= 0.0:
            raise ValueError(f"Percussion stage beats must be >0 in '{text}'")
        pieces = [piece.strip() for piece in payload.split("|") if piece.strip()]
        if not pieces:
            raise ValueError(f"Percussion stage '{text}' missing pattern payload")

        main: Pattern | None = None
        fills: list[Pattern] = []
        for piece in pieces:
            if piece.startswith("@"):
                if not groups:
                    raise ValueError(
                        f"Percussion stage '{text}' references {piece} without --perc-lib")
                its_main, its_fills = groove(piece[1:])
                main = its_main if main is None else main
                fills += its_fills
            elif main is None:
                main = parse_pattern(piece, drum_map)
            else:
                fills.append(parse_pattern(piece, drum_map))
        if main is None:
            raise ValueError(f"Percussion stage '{text}' did not resolve a main pattern")
        return PercStage(beats=beats, main=main, fills=tuple(fills) or None)

    main_text = HOME.perc_main if perc.get("main") is None else perc["main"]
    main = parse_pattern(main_text, drum_map) if main_text else []
    fills = perc.get("interrupters")
    fills = parse_many_patterns(HOME.perc_interrupters if fills is None else fills, drum_map)
    if main_key:
        its_main, its_fills = groove(main_key)
        main = main if its_main is None else its_main
        fills += its_fills
    for key in fill_keys:
        fills += groove(key)[1]

    curve = perc.get("fill_curve")
    return PercPlan(main=main, interrupters=fills,
                    stages=[stage(text) for text in stages] or None,
                    fill_curve=_fill_curve(curve) if curve else None)


def _fill_curve(text: str) -> tuple[float, float]:
    """``start:end``, each a share from 0 to 1."""
    parts = [part.strip() for part in text.split(":") if part.strip()]
    if len(parts) != 2:
        raise ValueError("--perc-fill-curve must be 'start:end' within [0,1]")
    try:
        start, end = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise ValueError("--perc-fill-curve expects numeric values") from exc
    if not (0.0 <= start <= 1.0 and 0.0 <= end <= 1.0):
        raise ValueError("perc fill curve values must be within [0,1]")
    return (start, end)
