# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""A groove: one chord chart and one drum loop, held for a length of time.

:func:`groove_spec` writes resolved parameters (see :mod:`params`) as a piece of
one section, which :mod:`arrangement` renders like any song. What is said here is
only what makes a groove: where its chords come from and how long it lasts.
"""
from __future__ import annotations

import random

from musicgen.arrangement import BEATS_PER_BAR, SongSpec
from musicgen.chord_tokens import CIRCLE_OF_FIFTHS, key_roots
from musicgen.composition import build_progression, next_mode_picker
from musicgen.errors import SpecError
from musicgen.ground import HOME
from musicgen.notes import DUR_MAP, VOICE_ORDER
from musicgen.settings import MAX_SECONDS, SETTINGS, out_of_range
from musicgen.song_schema import to_song


__all__ = ["groove_spec"]


def groove_spec(args, rng=None) -> SongSpec:
    """The groove that ``args`` (a parsed spec) describes, as a one-section piece.

    Its chart is ``keys``, or the ground state's home chord when there are none;
    with ``random_roots``, a circle of fifths shuffled afresh. It plays for
    ``seconds``, the chart cycling to fill them, or with ``full_progression`` for
    one pass of the chart. A pass longer than ``MAX_SECONDS`` is cut there, with
    a warning in the spec's ``warnings``.

    Draws from ``rng`` (default: the global ``random`` module) to shuffle the
    roots and to choose chords for the bare ones.
    """
    if args.random_roots:
        roots = list(CIRCLE_OF_FIFTHS)
        (rng or random).shuffle(roots)
    else:
        roots = key_roots((args.keys or "").strip(" ,") or HOME.keys)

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
    if beats * 60.0 / args.bpm > MAX_SECONDS:
        warnings.append(out_of_range("seconds", beats * 60.0 / args.bpm, MAX_SECONDS))
        beats = MAX_SECONDS * args.bpm / 60.0

    section = to_song({s.name: getattr(args, s.name) for s in SETTINGS if s.song})
    section |= {
        "name": "groove",
        "keys": ",".join(roots),
        "progression": progression,
        "bars": beats / BEATS_PER_BAR,
        "voices": _voices(args),
    }
    if args.no_perc:
        section["perc"] = {}
    if args.lead:  # off, a groove has no lead and draws nothing for one
        section["lead"] = {"instrument": args.lead_instrument, "motif": args.lead_motif or None,
                           "density": args.lead_density, "rests": args.lead_rests,
                           "register": args.lead_register}
    return SongSpec(
        title="groove",
        tempo=args.bpm,
        soundfont=args.sf2,
        vel_mode_chords=args.velocity_mode_chords,
        vel_mode_drums=args.velocity_mode_drums,
        sections=[section],
        pan_spread=args.pan_spread,
        warnings=warnings,
        split_stems=args.split_stems,
        with_lead=bool(args.lead),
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
    return voices
