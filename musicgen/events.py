# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The event stream: what a piece is made of, and how it reaches MIDI.

An event is one of the small frozen types below. Every one has a ``when`` (in
beats); the ones that last have a ``dur``. :mod:`arrangement` builds the list of
events for a whole piece and hands it to :func:`render_events`, which applies
swing and dispatches each event onto a :class:`midiout.MidiOut`.

Silence is stated, not inferred: a :class:`Rest` covers each stretch where a
lane (the chord timeline, or the drums) plays nothing — a written rest token,
or a span with no groove at all. So the drum lane tiles the piece end to end,
and the chord lane tiles it wherever harmony is rendered as chords.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Callable, Iterable, Union

from musicgen.notes import VOICE_ORDER
from musicgen.percussion.tokens import PercHit

if TYPE_CHECKING:
    from musicgen.midiout import MidiOut

__all__ = [
    "Tempo", "Program", "Control", "Note", "BlockChord", "DenseChord",
    "DrumHits", "Rest", "Event", "CHORDS", "DRUMS",
    "drum_events", "lane_rests", "sort_events", "apply_swing", "render_events",
]

CHORDS = "chords"
DRUMS = "drums"

_EPS = 1e-9


@dataclass(frozen=True, slots=True)
class Tempo:
    """The tempo changes to ``bpm`` at ``when``."""
    when: float
    bpm: float


@dataclass(frozen=True, slots=True)
class Program:
    """``voice``'s channel switches to GM ``program`` at ``when``."""
    when: float
    voice: str
    program: int


@dataclass(frozen=True, slots=True)
class Control:
    """A control change (e.g. CC91 reverb) on ``target`` — a voice, or
    ``"drums"`` for the drum channel — at ``when``. ``moving``: one step of a
    path, which goes on the part's automation track (``MidiOut.automate_at``)."""
    when: float
    target: str
    control: int
    value: int
    moving: bool = False


@dataclass(frozen=True, slots=True)
class Note:
    """One voice sounds ``pitch`` for ``dur`` beats."""
    when: float
    dur: float
    voice: str
    pitch: int
    straight: bool = False  # a note of a fitted group (a tuplet): swing leaves it


@dataclass(frozen=True, slots=True)
class BlockChord:
    """A four-voice (soprano, alto, tenor, bass) chord struck together."""
    when: float
    dur: float
    notes: tuple[int, int, int, int]
    straight: bool = False  # a note of a fitted group (a tuplet): swing leaves it


@dataclass(frozen=True, slots=True)
class DenseChord:
    """A chord with every tone voiced (``--voicing dense``), any size. With split
    stems its notes are shared out among ``voices``."""
    when: float
    dur: float
    notes: tuple[int, ...]
    voices: tuple[str, ...] = VOICE_ORDER
    straight: bool = False  # a note of a fitted group (a tuplet): swing leaves it


@dataclass(frozen=True, slots=True)
class DrumHits:
    """One step of the drum lane: these hits, then silence until ``dur``. ``part``
    is whose drum track: the drums', or a drum layer's."""
    when: float
    dur: float
    hits: tuple[PercHit, ...]
    part: str = DRUMS
    straight: bool = False  # a note of a fitted group (a tuplet): swing leaves it


@dataclass(frozen=True, slots=True)
class Rest:
    """``lane`` (:data:`CHORDS` or :data:`DRUMS`) is silent for ``dur``."""
    when: float
    dur: float
    lane: str


Event = Union[Tempo, Program, Control, Note, BlockChord, DenseChord, DrumHits, Rest]

_TIMED = (Note, BlockChord, DenseChord, DrumHits, Rest)


def _rank(ev: Event) -> int:
    """Order among events at the same beat: tempo, then programs and
    controls, then voices, then chords, then drums — a lane's rests sort
    with the lane they silence."""
    if isinstance(ev, Tempo):
        return 0
    if isinstance(ev, (Program, Control)):
        return 1
    if isinstance(ev, Note):
        return 2
    if isinstance(ev, (BlockChord, DenseChord)):
        return 3
    if isinstance(ev, Rest):
        return 3 if ev.lane == CHORDS else 4
    return 4


def sort_events(events: Iterable[Event]) -> list[Event]:
    """Time order, :func:`_rank` within a beat; stable, so events of the same
    kind at the same beat keep the order they were built in."""
    return sorted(events, key=lambda e: (e.when, _rank(e)))


def lane_rests(spans: Iterable[tuple[float, float]], lane: str,
               start: float, end: float) -> list[Rest]:
    """The :class:`Rest` events that fill the silences of a lane.

    ``spans`` are the lane's sounding ``(when, dur)`` stretches in time order;
    every gap between ``start``, them, and ``end`` becomes a rest.
    """
    out: list[Rest] = []
    cursor = start
    for when, dur in spans:
        if when > cursor + _EPS:
            out.append(Rest(cursor, when - cursor, lane))
        cursor = max(cursor, when + dur)
    if end > cursor + _EPS:
        out.append(Rest(cursor, end - cursor, lane))
    return out


def drum_events(drum_tl: list[tuple[float, float, list[PercHit]]],
                start: float, end: float) -> list[Event]:
    """A drum timeline ``[(when, dur, hits)]`` (beats relative to ``start``)
    as drum-lane events covering ``start`` to ``end``: a step with hits is
    :class:`DrumHits`, a written rest token is a :class:`Rest` of its own,
    and any stretch the timeline doesn't reach (no groove at all, or a
    groove that stops early) is a :class:`Rest` too."""
    steps = [(start + when, dur, hits) for when, dur, hits in drum_tl]
    events: list[Event] = [DrumHits(w, d, tuple(h), straight=all(x.straight for x in h))
                           if h else Rest(w, d, DRUMS) for w, d, h in steps]
    events += lane_rests([(w, d) for w, d, _ in steps], DRUMS, start, end)
    return sort_events(events)


def _swing_time(t: float, s: float) -> float:
    """Warp a beat position ``t`` for a swing amount ``s`` (0 = straight).

    Each beat is split at its midpoint into two eighths; the on-beat eighth is
    stretched and the off-beat squeezed, so the "and" lands at ``0.5 + s/3`` of the
    beat while beat boundaries (whole numbers) stay put. At ``s = 0.5`` it is on the
    triplet (2/3); at 0.75, the most the setting takes, a dotted eighth and a
    sixteenth (3/4).
    """
    k = s * 2 / 3
    b = math.floor(t)
    f = t - b
    if f < 0.5:
        return b + f * (1.0 + k)
    return b + 0.5 * (1.0 + k) + (f - 0.5) * (1.0 - k)


def apply_swing(events: list[Event], swing_at: Callable[[float], float]) -> list[Event]:
    """Return ``events`` with every start (and end, to keep durations honest)
    warped by :func:`_swing_time`.

    ``swing_at(beat)`` gives the swing of each whole beat. A beat swings by one
    amount from start to end and its edges stay put, so wherever the amount
    changes, notes that met still meet. An event in straight beats is untouched,
    and so is a ``straight`` one: a note of a fitted group (a tuplet), already
    written uneven.
    """
    out = []
    for ev in events:
        if getattr(ev, "straight", False):
            out.append(ev)
            continue
        end = ev.when + ev.dur if isinstance(ev, _TIMED) else ev.when
        s0, s1 = swing_at(math.floor(ev.when)), swing_at(math.floor(end))
        if s0 or s1:
            w0 = _swing_time(ev.when, s0)
            ev = (replace(ev, when=w0, dur=max(0.0, _swing_time(end, s1) - w0))
                  if isinstance(ev, _TIMED) else replace(ev, when=w0))
        out.append(ev)
    return out


def render_events(midi: MidiOut, events: list[Event], intensity_at=None,
                  swing_at=None) -> None:
    """Write an event stream onto a MidiOut, time-sorted.

    Each event lands at its own ``when`` — MidiOut keeps every track's
    position — so the stream can be built in any order. Call
    ``midi.flush_to_end`` afterwards.

    ``intensity_at(when_beats)`` (default: constant 1.0) scales each event's
    base velocity — chord/voice base 78 -> ``78 * intensity``, dense-chord
    base 74 similarly, and drum hits via ``MidiOut.drums_block``'s
    ``vel_scale``. This is how a section's ``dynamics.intensity`` reaches the
    note-on velocities without every render path knowing about dynamics.

    ``swing_at(beat)`` (default: straight) delays the off-beats of each beat, as
    in :func:`apply_swing`.
    """
    for ev in sort_events(apply_swing(events, swing_at) if swing_at else events):
        intensity = intensity_at(ev.when) if intensity_at else 1.0
        match ev:
            case Note():
                midi.play_voice_note(ev.voice, ev.pitch, ev.when, ev.dur,
                                     base=round(78 * intensity))
            case BlockChord():
                midi.chord_block(ev.notes, ev.dur, ev.when, base=round(78 * intensity))
            case DenseChord():
                midi.dense_block(list(ev.notes), ev.dur, ev.when,
                                 base=round(74 * intensity), voices=ev.voices)
            case DrumHits():
                midi.drums_block(list(ev.hits), ev.dur, ev.when, vel_scale=intensity,
                                 part=ev.part)
            case Rest(lane="drums"):
                midi.drum_rest(ev.when, ev.dur)
            case Rest():
                pass  # chord tracks place every note at its own position
            case Tempo():
                midi.set_tempo_at(ev.bpm, ev.when)
            case Program():
                midi.program_change_at(ev.voice, ev.program, ev.when)
            case Control(moving=True):
                midi.automate_at(ev.target, ev.control, ev.value, ev.when)
            case Control(target="drums"):
                midi.drum_control_change_at(ev.control, ev.value, ev.when)
            case Control():
                midi.control_change_at(ev.target, ev.control, ev.value, ev.when)
            case _:
                raise TypeError(f"not an event: {ev!r}")
