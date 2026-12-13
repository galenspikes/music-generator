# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The flat render: one chord chart + one groove, looped to a length.

:func:`build_flat_midi` turns resolved parameters (see :mod:`params`) into an
in-memory :class:`midiout.MidiOut`. It is the non-song path shared by the
CLI and the web API; multi-section songs go through :mod:`arrangement`.
"""
from __future__ import annotations

import logging
import random

from musicgen.chord_tokens import key_roots
from musicgen.composition import build_progression, next_mode_picker
from musicgen.errors import SpecError
from musicgen.events import render_events
from musicgen.ground import HOME
from musicgen.instruments import resolve_instrument
from musicgen.lanes import Drums, Section, build_section
from musicgen.midiout import MidiOut
from musicgen.notes import DUR_MAP, VOICE_ORDER
from musicgen.percussion.drum_map import drum_note
from musicgen.percussion.timeline import build_perc_from_args
from musicgen.percussion.tokens import parse_chord_interrupters, parse_pocket_spec

log = logging.getLogger(__name__)

__all__ = ["build_flat_midi"]


def build_flat_midi(args, rng=None,
                    drum_map: dict[str, int] | None = None) -> tuple[MidiOut, dict]:
    """Render the flat chord-progression path into an in-memory MidiOut.

    Shared by the CLI (``main``) and the web API. Pure with respect to disk: it
    writes nothing and performs no manifest/catalog side effects — the caller
    owns output paths and metadata. Returns ``(midi, meta)`` where ``meta``
    carries the derived fields the CLI manifest records. RNG-consumption order
    matches the original inline ``main`` body, so seeded output is identical.

    ``rng`` (any random.Random-like source) and ``drum_map`` may be injected
    for hermetic, concurrency-safe generation; they default to the global
    ``random`` module and the process-global active drum map, so the seeded
    CLI behaviour is unchanged.

    Root selection: ``--keys`` (a user-authored chart), cycled to fill the
    piece; without it, the ground state's home chord. ``--random-roots``
    ignores ``--keys`` and instead shuffles a circle-of-fifths each run.
    ``--full-progression`` plays the roots through once with no
    repeats/looping, instead of the default cycle.
    """
    r = rng or random
    tpb = 480
    beats_total = (args.seconds * args.bpm) / 60.0
    chord_len_beats = DUR_MAP[args.chord_len]

    if args.random_roots:
        roots = key_roots("complete", None)
        r.shuffle(roots)
        max_ch = 9999
    else:
        roots = key_roots("ostinato", (args.keys or "").strip() or HOME.keys)
        max_ch = None if args.full_progression else 9999

    seq = build_progression(roots, args.chords, args.chords_order,
                            max_chords=max_ch, rng=rng)

    picker = next_mode_picker(args.chords, args.chords_order, rng=rng)
    preview_modes = [picker() for _ in range(16)]

    chord_intr = parse_chord_interrupters(
        args.chord_interrupters) if args.chord_interrupters else None

    perc_plan = build_perc_from_args(args, drum_map=drum_map)
    section = Section(
        beats=beats_total,
        chords=seq,
        chord_len=chord_len_beats,
        chord_motifs=chord_intr,
        chord_fill_rate=args.chord_fill_rate,
        satb_style=args.satb_style,
        dense=args.voicing == "dense",
        split_stems=args.split_stems,
        block_chords=True,
        bass_style=args.bass_style,
        bass_step=args.bass_step,
        bass_lock_kick=args.bass_lock_kick,
        counterpoint_step=args.counterpoint_step,
        suspension_prob=args.counterpoint_suspension_prob,
        anticipation_prob=args.counterpoint_anticipation_prob,
        drums=Drums(
            main=perc_plan.main,
            fills=perc_plan.interrupters,
            fill_rate=args.perc_fill_rate,
            stages=perc_plan.stages,
            fill_curve=perc_plan.fill_curve,
            ghost_rate=args.perc_ghost_rate,
            ghost_note=(drum_note(args.perc_ghost_note, drum_map)
                        if args.perc_ghost_rate > 0.0 else 38),
            pocket=(parse_pocket_spec(args.perc_pocket, drum_map=drum_map)
                    if args.perc_pocket else {})))

    midi = MidiOut(args.bpm, None, tpb=tpb,
                   vel_mode_chords=args.velocity_mode_chords,
                   vel_mode_drums=args.velocity_mode_drums,
                   split_stems=args.split_stems,
                   swing=getattr(args, "swing", 0.0),
                   pan_spread=getattr(args, "pan_spread", 0.0),
                   rng=rng)

    program = resolve_instrument(args.instrument)

    voice_programs: dict[str, int] = {}
    for spec in args.voice_instrument:
        if "=" not in spec:
            raise SpecError(
                f"--voice-instrument expects VOICE=NAME, got '{spec}'")
        voice, name = (part.strip() for part in spec.split("=", 1))
        voice = voice.lower()
        if voice not in VOICE_ORDER:
            raise SpecError(
                f"--voice-instrument unknown voice '{voice}'; "
                f"choose from {', '.join(VOICE_ORDER)}")
        if not name:
            raise SpecError(
                f"--voice-instrument missing instrument name in '{spec}'")
        voice_programs[voice] = resolve_instrument(name)
    if voice_programs and not args.split_stems:
        log.warning(
            "--voice-instrument has no effect without split stems "
            "(all voices share one channel); ignoring per-voice instruments.")
        voice_programs = {}

    midi.set_voice_programs(voice_programs, program)

    events, _voices = build_section(section, rng=rng)
    render_events(midi, events)
    midi.flush_to_end(beats_total)

    meta = {
        "chord_family_preview_first16": preview_modes,
        "perc_stages_declared": len(perc_plan.stages or []),
        "perc_fill_curve": perc_plan.fill_curve,
    }
    return midi, meta
