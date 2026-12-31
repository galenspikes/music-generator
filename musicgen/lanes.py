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

A song's **layers** run beside its sections, on their own timeline:
:func:`build_layer` builds one from the song's start to its end, whatever
sections sound under it, drawing from a random source of its own.
"""
from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass, field, replace

from musicgen import lead as leadgen
from musicgen import melody as mel
from musicgen import process as proc
from musicgen.composition import (
    build_harmony_events, place_chords, voice_chords, voice_dense)
from musicgen.events import (
    CHORDS, BlockChord, Control, DenseChord, DrumHits, Event, Note, Program, drum_events,
    lane_rests)
from musicgen.notes import SOP_RANGE, SUSTAIN, VOICE_ORDER, ChordDef, parse_key_name
from musicgen.percussion.timeline import (
    PercStage, add_ghost_notes, apply_pocket, build_drum_segment, build_drum_timeline_stages,
    build_drum_timeline_with_fills, kick_onsets)
from musicgen.percussion.tokens import PercHit
from musicgen.ramp import Value, at

log = logging.getLogger(__name__)

# A step shorter than this is rounding, not music: a fitted group's thirds added up as
# floats can fall a hair short of where a section ends.
_EPS = 1e-9

__all__ = ["Drums", "Melody", "Lead", "Section", "Built", "VoiceLeading", "build_section",
           "Layer", "LayerStep", "build_layer"]

Pattern = list[tuple[float, list[PercHit]]]                    # a parsed drum pattern
DrumTimeline = list[tuple[float, float, list[PercHit]]]        # (when, dur, hits)
ChordTimeline = list[tuple[float, float, tuple[int, int, int, int]]]  # (when, dur, SATB)


# --- what a section asks for ---------------------------------------------------------

@dataclass(frozen=True)
class Drums:
    """The groove: a main pattern, looped, and what varies it."""
    main: Pattern
    fills: list[Pattern] | None = None
    fill_rate: Value = 0.0
    stages: list[PercStage] | None = None         # patterns that change as it goes
    ghost_rate: Value = 0.0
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
    density: Value
    rests: Value
    register: str


@dataclass(frozen=True)
class Section:
    """One stretch of music, resolved. Lengths are in beats. A :data:`ramp.Value` can
    move across the section: the lane that uses it reads it at the beat it does."""
    beats: float
    chords: list[ChordDef]                         # cycled to fill the section
    chord_len: Value
    satb_style: str
    bass_style: str
    bass_step: Value
    bass_lock_kick: bool
    counterpoint_step: Value
    suspension_prob: Value
    anticipation_prob: Value
    drums: Drums
    chart_len: int | None = None                   # chords in one pass; None: all of them
    chord_motifs: list[list[tuple[float, str]]] | None = None  # chord interrupters
    chord_fill_rate: Value = 0.0
    dense: bool = False                            # every chord tone, not four voices
    split_stems: bool = True                       # each voice on its own channel
    block_chords: bool = False                     # strike a chord as one event
    key: str | None = None                         # for melody and lead; None: inferred
    mode: str | None = None
    melody: Melody | None = None
    lead: Lead | None = None
    process: proc.Process | None = None            # its melody or drums, changed each pass
    pedal: str = "off"                             # the sustain pedal: off, held or change


@dataclass(frozen=True)
class LayerStep:
    """One step of a layer: ``beats`` of its material looped at the material's own
    length, or of silence if it has none."""
    beats: float
    melody: Melody | None = None
    drums: Drums | None = None
    key: str | None = None                         # None: the key of the section under it
    mode: str | None = None
    process: proc.Process | None = None            # its melody or drums, changed each pass


@dataclass(frozen=True)
class Layer:
    """A part on its own timeline beside the sections, its steps one after another."""
    name: str
    steps: tuple[LayerStep, ...]
    program: int | None = None                     # None: drums, on the drum channel
    mix: tuple[tuple[int, int], ...] = ()          # (control, value), at its start

    @property
    def beats(self) -> float:
        return sum(step.beats for step in self.steps)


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
    straight: tuple[float, ...] = ()               # chords from a fitted group (a tuplet)


# --- the section ---------------------------------------------------------------------

def build_section(section: Section, start: float = 0.0,
                  voices: VoiceLeading = VoiceLeading(),
                  rng=None) -> tuple[list[Event], VoiceLeading]:
    """A section's events, from ``start`` on the piece's timeline, and where its
    voices ended up (pass it to the next section to lead on from them)."""
    straight: list[float] = []
    placed = place_chords(section.chords, section.beats, section.chord_len,
                          section.chord_motifs, section.chord_fill_rate, rng=rng,
                          straight=straight)
    chords = voice_chords(placed, static=section.satb_style == "static",
                          prev_sop=voices.soprano, bass_anchor=voices.bass)
    if chords:
        soprano, _alto, _tenor, bass = chords[-1][2]
        voices = VoiceLeading(soprano, bass)
    drums = _in_passes(section.drums, section.process, section.beats)
    built = Built(placed, chords, _drum_timeline(drums, section.beats, rng), tuple(straight))

    events = drum_events(built.drums, start, start + section.beats)
    for lane in (_harmony, _melody, _lead, _pedal):
        events += lane(section, built, start, rng)
    return events, voices


# --- the sustain pedal ---------------------------------------------------------------

# How long after a chord the pedal goes down again, under ``change``: a 32nd note.
REPRESS = 0.125


def _pedal(section: Section, built: Built, start: float, _rng) -> list[Event]:
    """The sustain pedal on the voices' channels (and so a melody on the soprano's), not
    the lead's or the drums'. ``held``: down from the section's first beat to its end.
    ``change``: pressed a 32nd note after each chord sounds and lifted as the next one
    does, so each rings into the next without blurring with it. Lifted at the end either
    way: a held section after a held one joins it (``arrangement.build_events``)."""
    if section.pedal == "off":
        return []
    if section.pedal == "held":
        moves = [(0.0, 127), (section.beats, 0)]
    else:  # a chord too short to press under is left dry
        onsets = [when for when, _dur, _chord in built.placed]
        moves = [move for when, up in zip(onsets, onsets[1:] + [section.beats])
                 if when + REPRESS < up for move in ((when + REPRESS, 127), (up, 0))]
    parts = VOICE_ORDER if section.split_stems else ("ensemble",)
    return [Control(start + when, part, SUSTAIN, value, moving=True)
            for when, value in moves
            for part in parts]


# --- drums ---------------------------------------------------------------------------

def _in_passes(drums: Drums, process: proc.Process | None, beats: float) -> Drums:
    """``drums`` with a drum process's passes as its stages, one for each."""
    if process is None or process.on != "drums" or not drums.main:
        return drums
    passes = proc.timeline(process, drums.main, _pattern_beats, beats)
    return replace(drums, stages=[PercStage(end - when, shown) for when, end, shown in passes])


def _pattern_beats(pattern: Pattern) -> float:
    return sum(dur for dur, _hits in pattern)


def _drum_timeline(drums: Drums, beats: float, rng) -> DrumTimeline:
    if drums.stages:
        timeline = build_drum_timeline_stages(
            drums.stages, beats, drums.main, drums.fills, drums.fill_rate, rng=rng)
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
    """The four voices (or a dense chord), with a chord struck in a fitted group (a
    tuplet) marked, so swing leaves it where it is."""
    events = _voices(section, built, start, rng)
    if not built.straight:
        return events
    onsets = {round(start + when, 9) for when in built.straight}
    return [replace(ev, straight=True)
            if isinstance(ev, (Note, BlockChord, DenseChord)) and round(ev.when, 9) in onsets
            else ev for ev in events]


def _voices(section: Section, built: Built, start: float, rng) -> list[Event]:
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
        length = at(section.chord_len, when)
        spans.append((when, min(when + length, section.beats), chord))
        when += length
    return spans


def _melody(section: Section, built: Built, start: float, rng) -> list[Event]:
    """The tune on the soprano's channel, repeated to fill the section, or a melody
    process's figures, each repeated to fill its pass."""
    if not section.melody:
        return []
    tune = mel.parse_melody(section.melody.text)
    process = section.process if section.process and section.process.on == "melody" else None
    passes = (proc.timeline(process, tune, _tune_beats, section.beats) if process
              else [(0.0, section.beats, tune)])
    tonic, mode = _key(section)
    relative = section.melody.relative
    roots = ([(a, b, chord.root_pc) for a, b, chord in _chord_spans(section)]
             if relative == "chord" else None)
    events: list[Event] = []
    for when, end, figure in passes:
        shifted = ([(a - when, b - when, pc) for a, b, pc in roots if b > when and a < end]
                   if roots else None)
        events += [Note(start + when + offset, dur, "soprano", note, straight=straight)
                   for offset, dur, note, straight in
                   _figure(figure, end - when, tonic, mode, relative, shifted)]
    return events


def _tune_beats(tune: list[mel.MelodyNote]) -> float:
    return sum(note.beats for note in tune)


def _figure(tune: list[mel.MelodyNote], beats: float, tonic: int, mode: str, relative: str,
            roots: list[tuple[float, float, int]] | None
            ) -> list[tuple[float, float, int, bool]]:
    """``tune`` played round and round for ``beats``, its last note cut there: (when,
    dur, pitch, straight), straight for a note of a fitted group."""
    tune_beats = _tune_beats(tune)
    if tune_beats <= 0:
        return []
    repeats = max(1, math.ceil(beats / tune_beats - _EPS))
    low, high = SOP_RANGE
    played = tune * repeats
    sounding = [note.straight for note in played if not note.is_rest and note.degree is not None]
    notes = []
    for (when, dur, note), straight in zip(mel.realize_melody(
            played, tonic, mode, base_octave=5, lo=low, hi=high,
            relative=relative, chord_roots=roots), sounding):
        if when >= beats - _EPS:
            break
        dur = min(dur, beats - when)
        if dur > _EPS:
            notes.append((when, dur, note, straight))
    return notes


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
            *(Note(start + when, dur, "lead", note, straight=straight)
              for when, dur, note, straight in line)]


# --- layers ----------------------------------------------------------------------------

Under = list[tuple[float, float, Section]]         # (from, to, section) on the song's timeline


def build_layer(layer: Layer, start: float, end: float, under: Under,
                rng=None) -> list[Event]:
    """A layer's events from ``start`` to ``end`` on the song's timeline: its steps
    one after another, each looping its material to fill its length, then silence.

    ``under`` is where each section sounds. A melody takes its key, and with
    ``relative: chord`` its chords, from the section sounding under each note
    (with none, C major unless the step names a key). Draws only from ``rng``:
    give it the layer's own, so the other parts play as they would without it.
    """
    events: list[Event] = []
    if layer.program is not None:
        events.append(Program(start, layer.name, layer.program))
    events += [Control(start, layer.name, control, value) for control, value in layer.mix]
    when = start
    for step in layer.steps:
        if when >= end - _EPS:
            break
        until = min(when + step.beats, end)
        if step.melody:
            tune = mel.parse_melody(step.melody.text)
            process = step.process if step.process and step.process.on == "melody" else None
            passes = (proc.timeline(process, tune, _tune_beats, until - when) if process
                      else [(0.0, until - when, tune)])
            for begin, finish, figure in passes:
                events += _layer_melody(layer.name, step, figure, when + begin, when + finish, under)
        elif step.drums:
            drums = _in_passes(step.drums, step.process, until - when)
            events += [DrumHits(when + at, dur, tuple(hits), layer.name,
                                straight=all(hit.straight for hit in hits))
                       for at, dur, hits in _drum_timeline(drums, until - when, rng)
                       if hits]
        when += step.beats
    return events


def _layer_melody(voice: str, step: LayerStep, tune: list[mel.MelodyNote], start: float,
                  end: float, under: Under) -> list[Event]:
    """A step's ``tune`` (its melody, or a pass of its process), from ``start``, round
    and round until ``end``."""
    if sum(note.beats for note in tune) <= 0:
        return []
    keys: dict[int, tuple[int, str]] = {}
    spans: dict[int, list[tuple[float, float, ChordDef]]] = {}
    low, high = SOP_RANGE
    events: list[Event] = []
    when = start
    while when < end - _EPS:
        for note in tune:
            if when >= end - _EPS:
                break
            if not note.is_rest and note.degree is not None:
                placed = next(((a, sec) for a, b, sec in under if a <= when < b), None)
                section = placed[1] if placed else None
                if section is not None and id(section) not in keys:
                    keys[id(section)] = _key(section)
                tonic, mode = _step_key(step, keys.get(id(section)))
                roots = None
                if step.melody.relative == "chord" and section is not None:
                    chords = spans.setdefault(id(section), _chord_spans(section))
                    at = when - placed[0]
                    root = next((c.root_pc for a, b, c in chords if a <= at < b), None)
                    roots = [(0.0, note.beats, root)] if root is not None else None
                (_, _, pitch), = mel.realize_melody(
                    [note], tonic, mode, base_octave=5, lo=low, hi=high,
                    relative=step.melody.relative, chord_roots=roots)
                events.append(Note(when, min(note.beats, end - when), voice, pitch,
                                   straight=note.straight))
            when += note.beats
    return events


def _step_key(step: LayerStep, under: tuple[int, str] | None) -> tuple[int, str]:
    """A step's (tonic pitch class, mode): its own, or the section's under it."""
    if step.key:
        tonic, is_minor = parse_key_name(step.key)
        return tonic, step.mode or ("minor" if is_minor else "major")
    tonic, mode = under or (0, "major")
    return tonic, step.mode or mode
