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

from musicgen.composition import (
    build_chord_timeline, build_dense_timeline, build_harmony_events, build_progression,
    fill_chords_to_end, next_mode_picker, truncate_timeline_to)
from musicgen.errors import SpecError
from musicgen.events import render_events
from musicgen.midiout import MidiOut
from musicgen.notes import DUR_MAP, VOICE_ORDER
from musicgen.instruments import resolve_instrument
from musicgen.percussion.timeline import (
    add_ghost_notes, apply_pocket, build_drum_timeline_from_main, build_drum_timeline_stages,
    build_drum_timeline_with_fills, build_perc_from_args, kick_onsets)
from musicgen.percussion.drum_map import get_drum_map
from musicgen.percussion.tokens import parse_chord_interrupters, parse_pocket_spec
from musicgen.chord_tokens import key_roots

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

    Root selection: ``--keys`` (a user-authored chart) is used by default,
    cycled to fill the piece. ``--random-roots`` ignores ``--keys`` and instead
    shuffles a circle-of-fifths each run. ``--full-progression`` plays the
    roots through once with no repeats/looping, instead of the default cycle
    (applies to either ``--keys`` or the circle-of-fifths fallback).
    """
    r = rng or random
    tpb = 480
    beats_total = (args.seconds * args.bpm) / 60.0
    chord_len_beats = DUR_MAP[args.chord_len]

    if args.random_roots:
        roots = key_roots("complete", None)
        r.shuffle(roots)
        max_ch = 9999
    elif args.keys:
        roots = key_roots("ostinato", args.keys)
        max_ch = None if args.full_progression else 9999
    else:
        roots = key_roots("complete", None)
        if not args.full_progression:
            r.shuffle(roots)
        max_ch = None if args.full_progression else 9999

    seq = build_progression(roots, args.chords, args.chords_order,
                            max_chords=max_ch, rng=rng)

    picker = next_mode_picker(args.chords, args.chords_order, rng=rng)
    preview_modes = [picker() for _ in range(16)]

    chord_intr = parse_chord_interrupters(
        args.chord_interrupters) if args.chord_interrupters else None

    chord_tl = build_chord_timeline(seq, beats_total, chord_len_beats,
                                    chord_intr,
                                    chord_fill_rate=args.chord_fill_rate,
                                    static=(args.satb_style == "static"),
                                    rng=rng)
    chord_tl = fill_chords_to_end(chord_tl, beats_total)

    perc_plan = build_perc_from_args(args, drum_map=drum_map)
    main_pat = perc_plan.main
    intr_pats = perc_plan.interrupters
    stage_specs = perc_plan.stages or []
    fill_curve = perc_plan.fill_curve

    if stage_specs:
        drum_tl = build_drum_timeline_stages(stage_specs, beats_total, main_pat,
                                             intr_pats, args.perc_fill_rate,
                                             fill_curve, rng=rng)
    elif intr_pats and args.perc_fill_rate > 0.0:
        drum_tl = build_drum_timeline_with_fills(main_pat, intr_pats,
                                                 beats_total,
                                                 args.perc_fill_rate, rng=rng)
    else:
        drum_tl = build_drum_timeline_from_main(main_pat, beats_total)

    ch_end = 0.0 if not chord_tl else max(
        when + dur for (when, dur, _n) in chord_tl)
    drum_tl = truncate_timeline_to(drum_tl, ch_end)

    if args.perc_ghost_rate > 0.0:
        ghost_note = (drum_map or get_drum_map()).get(
            args.perc_ghost_note.lower(), 38)
        drum_tl = add_ghost_notes(drum_tl, rate=args.perc_ghost_rate,
                                  note=ghost_note, rng=rng)
    if getattr(args, "perc_pocket", None):
        drum_tl = apply_pocket(
            drum_tl, parse_pocket_spec(args.perc_pocket, drum_map=drum_map))

    bass_kick_times = kick_onsets(drum_tl) if args.bass_lock_kick else None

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

    if args.voicing == "dense":
        dense_tl = build_dense_timeline(seq, beats_total, chord_len_beats)
        events = [("densechord", w, d, notes) for (w, d, notes) in dense_tl]
        voice_max = max((w + d for w, d, _ in dense_tl), default=0.0)
    else:
        events, voice_max = build_harmony_events(
            chord_tl,
            satb_style=args.satb_style,
            bass_style=args.bass_style,
            bass_step=args.bass_step,
            bass_kick_times=bass_kick_times,
            counterpoint_step=args.counterpoint_step,
            counterpoint_suspension_prob=args.counterpoint_suspension_prob,
            counterpoint_anticipation_prob=args.counterpoint_anticipation_prob,
            split_stems=args.split_stems,
            logger=log,
            rng=rng,
        )

    for when, dur, hits in drum_tl:
        events.append(("drum", when, dur, hits))

    t_ch, t_dr, vmax = render_events(midi, events)
    voice_max = max(voice_max, vmax)
    midi.flush_to_end(max(t_ch, voice_max), t_dr, beats_total)

    meta = {
        "chord_family_preview_first16": preview_modes,
        "perc_stages_declared": len(stage_specs),
        "perc_fill_curve": fill_curve,
    }
    return midi, meta
