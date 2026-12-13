# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""A groove: one chord chart and one drum loop, held for a length of time.

:func:`groove_spec` writes resolved parameters (see :mod:`params`) as a piece of
one section, which :mod:`arrangement` renders like any song. What is said here is
only what makes a groove: where its chords come from and how long it lasts.
"""
from __future__ import annotations

import logging
import random

from musicgen.arrangement import BEATS_PER_BAR, SongSpec
from musicgen.chord_tokens import key_roots
from musicgen.composition import build_progression, next_mode_picker
from musicgen.errors import SpecError
from musicgen.ground import HOME
from musicgen.notes import DUR_MAP, VOICE_ORDER
from musicgen.settings import SETTINGS, out_of_range
from musicgen.song_schema import to_song

log = logging.getLogger(__name__)

__all__ = ["groove_spec"]


def groove_spec(args, rng=None, max_seconds: float | None = None) -> SongSpec:
    """The groove that ``args`` (a parsed spec) describes, as a one-section piece.

    Its chart is ``keys``, or the ground state's home chord when there are none;
    with ``random_roots``, a circle of fifths shuffled afresh. It plays for
    ``seconds``, the chart cycling to fill them, or with ``full_progression`` for
    one pass of the chart. ``max_seconds`` cuts a longer groove short, with a
    warning in the spec's ``warnings``.

    Draws from ``rng`` (default: the global ``random`` module) to shuffle the
    roots and to choose chords for the bare ones.
    """
    if args.random_roots:
        roots = key_roots("complete", None)
        (rng or random).shuffle(roots)
    else:
        roots = key_roots("ostinato", (args.keys or "").strip(" ,") or HOME.keys)

    # How many chords are drawn here, and the 16 draws after them, decide what
    # the rest of the piece draws: a saved seed relies on both.
    progression = build_progression(roots, args.chords, args.chords_order,
                                    max_chords=9999, rng=rng)
    pick = next_mode_picker(args.chords, args.chords_order, rng=rng)
    for _ in range(16):
        pick()

    beats = (len(roots) * DUR_MAP[args.chord_len] if args.full_progression
             else args.seconds * args.bpm / 60.0)
    warnings = []
    if max_seconds is not None and beats * 60.0 / args.bpm > max_seconds:
        warnings.append(out_of_range("seconds", beats * 60.0 / args.bpm, max_seconds))
        beats = max_seconds * args.bpm / 60.0

    section = to_song({s.name: getattr(args, s.name) for s in SETTINGS if s.song})
    section |= {
        "name": "groove",
        "keys": ",".join(roots),
        "progression": progression,
        "bars": beats / BEATS_PER_BAR,
        "voices": _voices(args),
        "voicing": args.voicing,
        "chord_interrupters": args.chord_interrupters,
        "chord_fill_rate": args.chord_fill_rate,
    }
    section["perc"] = {} if args.no_perc else section["perc"] | {
        "main_key": args.perc_main_key,
        "interrupter_keys": args.perc_intr_keys,
        "stages": args.perc_stages,
        "fill_curve": args.perc_fill_curve,
    }
    return SongSpec(
        title="groove",
        tempo=args.bpm,
        soundfont=args.sf2,
        vel_mode_chords=args.velocity_mode_chords,
        vel_mode_drums=args.velocity_mode_drums,
        sections=[section],
        swing=args.swing,
        pan_spread=args.pan_spread,
        warnings=warnings,
        split_stems=args.split_stems,
        block_chords=True,
        perc_library=args.perc_lib)


def _voices(args) -> dict[str, str]:
    """``--voice-instrument`` entries, as a section's ``voices``."""
    voices: dict[str, str] = {}
    for entry in args.voice_instrument:
        if "=" not in entry:
            raise SpecError(
                f"--voice-instrument expects VOICE=NAME, got '{entry}'")
        voice, name = (part.strip() for part in entry.split("=", 1))
        voice = voice.lower()
        if voice not in VOICE_ORDER:
            raise SpecError(
                f"--voice-instrument unknown voice '{voice}'; "
                f"choose from {', '.join(VOICE_ORDER)}")
        if not name:
            raise SpecError(
                f"--voice-instrument missing instrument name in '{entry}'")
        voices[voice] = name
    if voices and not args.split_stems:
        log.warning(
            "--voice-instrument has no effect without split stems "
            "(all voices share one channel); ignoring per-voice instruments.")
    return voices
