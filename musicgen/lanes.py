# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The lanes: what turns one section's settings into events, one builder each.

A :class:`Section` is a stretch of music with everything resolved: its chords
are chosen, its drum patterns parsed, its instruments looked up. A groove is one
section and a song is several; :mod:`musicgen.arrangement` resolves each, and
:func:`build_section` builds it, so a musical feature is written here once.

The lanes are built in order, and each can read the ones before it, through
:class:`Built`:

1. **chords**: when each chord sounds, and its four voices
2. **drums**
3. **harmony**: the chords and the bass as notes (the bass can follow the kick)
4. **melody**: a written tune, in place of the soprano
5. **lead**: a hook on its own channel

That order is also the order they draw random numbers in, so changing it
changes what a saved seed plays.
"""
from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass, field

from musicgen import lead as leadgen
from musicgen import melody as mel
from musicgen.composition import (
    build_harmony_events, place_chords, voice_chords, voice_dense)
from musicgen.events import (
    CHORDS, BlockChord, DenseChord, Event, Note, Program, drum_events, lane_rests)
from musicgen.notes import SOP_RANGE, VOICE_ORDER, ChordDef, parse_key_name
from musicgen.percussion.timeline import (
    PercStage, add_ghost_notes, apply_pocket, build_drum_segment, build_drum_timeline_stages,
    build_drum_timeline_with_fills, kick_onsets)
from musicgen.percussion.tokens import PercHit

log = logging.getLogger(__name__)

__all__ = ["Drums", "Melody", "Lead", "Section", "Built", "VoiceLeading", "build_section"]

Pattern = list[tuple[float, list[PercHit]]]                    # a parsed drum pattern
DrumTimeline = list[tuple[float, float, list[PercHit]]]        # (when, dur, hits)
ChordTimeline = list[tuple[float, float, tuple[int, int, int, int]]]  # (when, dur, SATB)


# --- what a section asks for ---------------------------------------------------------

@dataclass(frozen=True)
class Drums:
    """The groove: a main pattern, looped, and what varies it."""
    main: Pattern
    fills: list[Pattern] | None = None
    fill_rate: float = 0.0
    stages: list[PercStage] | None = None         # patterns that change as it goes
    fill_curve: tuple[float, float] | None = None  # fill rate across the stages
    ghost_rate: float = 0.0
    ghost_note: int = 38
    pocket: dict[int, float] = field(default_factory=dict)  # drum note -> delay in beats
    closing_fill: float = 0.0                      # beats at the end given to a fill


@dataclass(frozen=True)
class Melody:
    """A tune in scale degrees, against the section's key or each chord."""
    text: str
    relative: str = "key"


@dataclass(frozen=True)
class Lead:
    """A hook developed from a motif (see :mod:`musicgen.lead`)."""
    program: int
    motif: str | None
    density: float
    rests: float
    register: str


@dataclass(frozen=True)
class Section:
    """One stretch of music, resolved. Lengths are in beats."""
    beats: float
    chords: list[ChordDef]                         # cycled to fill the section
    chord_len: float
    satb_style: str
    bass_style: str
    bass_step: float
    bass_lock_kick: bool
    counterpoint_step: float
    suspension_prob: float
    anticipation_prob: float
    drums: Drums
    chart_len: int | None = None                   # chords in one pass; None: all of them
    chord_motifs: list[list[tuple[float, str]]] | None = None  # chord interrupters
    chord_fill_rate: float = 0.0
    dense: bool = False                            # every chord tone, not four voices
    split_stems: bool = True                       # each voice on its own channel
    block_chords: bool = False                     # strike a chord as one event
    key: str | None = None                         # for melody and lead; None: inferred
    mode: str | None = None
    melody: Melody | None = None
    lead: Lead | None = None


@dataclass(frozen=True)
class VoiceLeading:
    """Where the soprano and bass were, so the next chord moves on from there."""
    soprano: int | None = None
    bass: int = 43


@dataclass
class Built:
    """What a section's earlier lanes play, in beats from its start."""
    placed: list[tuple[float, float, ChordDef]]    # (when, dur, chord)
    chords: ChordTimeline                          # the same, in four voices
    drums: DrumTimeline


# --- the section ---------------------------------------------------------------------

def build_section(section: Section, start: float = 0.0,
                  voices: VoiceLeading = VoiceLeading(),
                  rng=None) -> tuple[list[Event], VoiceLeading]:
    """A section's events, from ``start`` on the piece's timeline, and where its
    voices ended up (pass it to the next section to lead on from them)."""
    placed = place_chords(section.chords, section.beats, section.chord_len,
                          section.chord_motifs, section.chord_fill_rate, rng=rng)
    chords = voice_chords(placed, static=section.satb_style == "static",
                          prev_sop=voices.soprano, bass_anchor=voices.bass)
    if chords:
        soprano, _alto, _tenor, bass = chords[-1][2]
        voices = VoiceLeading(soprano, bass)
    built = Built(placed, chords, _drum_timeline(section.drums, section.beats, rng))

    events = drum_events(built.drums, start, start + section.beats)
    for lane in (_harmony, _melody, _lead):
        events += lane(section, built, start, rng)
    return events, voices


# --- drums ---------------------------------------------------------------------------

def _drum_timeline(drums: Drums, beats: float, rng) -> DrumTimeline:
    if drums.stages:
        timeline = build_drum_timeline_stages(
            drums.stages, beats, drums.main, drums.fills, drums.fill_rate,
            drums.fill_curve, rng=rng)
    else:
        timeline = build_drum_timeline_with_fills(
            drums.main, drums.fills, beats, drums.fill_rate, rng=rng)
    timeline = add_ghost_notes(timeline, rate=drums.ghost_rate, note=drums.ghost_note, rng=rng)
    timeline = apply_pocket(timeline, drums.pocket)
    return _with_closing_fill(timeline, beats, drums, rng)


def _playing_at(beat: float, drums: Drums) -> tuple[Pattern, list[Pattern] | None]:
    """The main pattern and the fills at ``beat``: its stage's, if it's in one."""
    for stage in drums.stages or []:
        if beat < stage.beats:
            return stage.main, list(stage.fills) if stage.fills else drums.fills
        beat -= stage.beats
    return drums.main, drums.fills


def _with_closing_fill(timeline: DrumTimeline, beats: float, drums: Drums,
                       rng=None) -> DrumTimeline:
    """``timeline`` with its last ``closing_fill`` beats replaced by a fill
    played back-to-back (the main pattern, if there are no fills)."""
    fill_beats = min(drums.closing_fill, beats)
    cut = beats - fill_beats
    main, fills = _playing_at(cut, drums)
    if fill_beats <= 0.0 or not main:
        return timeline
    kept = [(when, dur, hits) for when, dur, hits in timeline if when < cut]
    if kept and kept[-1][0] + kept[-1][1] > cut:
        when, _dur, hits = kept[-1]
        kept[-1] = (when, cut - when, hits)
    pattern = (rng or random).choice(fills) if fills else main
    return kept + build_drum_segment(cut, fill_beats, pattern, None, 0.0)


# --- harmony and bass ------------------------------------------------------------------

def _harmony(section: Section, built: Built, start: float, rng) -> list[Event]:
    if section.dense:
        # a melody has the soprano's channel to itself
        voices = VOICE_ORDER[1:] if section.melody else VOICE_ORDER
        dense: list[Event] = [DenseChord(start + when, dur, tuple(notes), voices)
                              for when, dur, notes in voice_dense(built.placed)]
        return dense + lane_rests([(e.when, e.dur) for e in dense],
                                  CHORDS, start, start + section.beats)
    events = build_harmony_events(
        built.chords,
        satb_style=section.satb_style,
        bass_style=section.bass_style,
        bass_step=section.bass_step,
        bass_kick_times=kick_onsets(built.drums) if section.bass_lock_kick else None,
        counterpoint_step=section.counterpoint_step,
        counterpoint_suspension_prob=section.suspension_prob,
        counterpoint_anticipation_prob=section.anticipation_prob,
        split_stems=section.split_stems,
        when_offset=start,
        end_beats=section.beats,
        arpeggio_voices=VOICE_ORDER[1:] if section.melody else VOICE_ORDER,
        logger=log,
        rng=rng)
    if section.block_chords and not section.melody:
        return events
    out: list[Event] = []
    for event in events:
        if isinstance(event, BlockChord):
            out += [Note(event.when, event.dur, voice, note)
                    for voice, note in zip(VOICE_ORDER, event.notes)]
        else:
            out.append(event)
    if section.melody:  # it takes the soprano's place
        out = [e for e in out if not (isinstance(e, Note) and e.voice == "soprano")]
    return out


# --- melody and lead -------------------------------------------------------------------

def _key(section: Section) -> tuple[int, str]:
    """The section's (tonic pitch class, mode): stated, or inferred from one pass
    of its chords."""
    if section.key:
        tonic, is_minor = parse_key_name(section.key)
        return tonic, section.mode or ("minor" if is_minor else "major")
    tonic, mode = mel.infer_key(section.chords[:section.chart_len])
    return tonic, section.mode or mode


def _chord_spans(section: Section) -> list[tuple[float, float, ChordDef]]:
    """(from, to, chord) for each chord in turn, at the section's chord length."""
    spans: list[tuple[float, float, ChordDef]] = []
    when = 0.0
    while when < section.beats and section.chords:
        chord = section.chords[len(spans) % len(section.chords)]
        spans.append((when, min(when + section.chord_len, section.beats), chord))
        when += section.chord_len
    return spans


def _melody(section: Section, built: Built, start: float, rng) -> list[Event]:
    """The tune on the soprano's channel, repeated to fill the section."""
    if not section.melody:
        return []
    tune = mel.parse_melody(section.melody.text)
    tune_beats = sum(note.beats for note in tune)
    if tune_beats <= 0:
        return []
    tonic, mode = _key(section)
    relative = section.melody.relative
    roots = ([(a, b, chord.root_pc) for a, b, chord in _chord_spans(section)]
             if relative == "chord" else None)
    repeats = max(1, math.ceil(section.beats / tune_beats))
    low, high = SOP_RANGE
    events: list[Event] = []
    for when, dur, note in mel.realize_melody(
            tune * repeats, tonic, mode, base_octave=5, lo=low, hi=high,
            relative=relative, chord_roots=roots):
        if when >= section.beats:
            break
        dur = min(dur, section.beats - when)
        if dur > 0:
            events.append(Note(start + when, dur, "soprano", note))
    return events


def _lead(section: Section, built: Built, start: float, rng) -> list[Event]:
    """The hook, over the full harmony."""
    lead = section.lead
    if not lead:
        return []
    tonic, mode = _key(section)
    line = leadgen.build_lead_events(
        _chord_spans(section), tonic, mode, motif_text=lead.motif, density=lead.density,
        rests=lead.rests, register=lead.register, rng=rng)
    return [Program(start, "lead", lead.program),
            *(Note(start + when, dur, "lead", note) for when, dur, note in line)]
