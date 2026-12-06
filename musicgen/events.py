# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The event stream: what every render path produces, and how it reaches MIDI.

An event is ``(kind, when_beats, dur_beats, payload)``; kinds are ``tempo``,
``program``, ``cc``, ``voice``, ``chord``, ``densechord`` and ``drum``. The
flat render (:mod:`flat_render`) and the arrangement renderer
(:mod:`arrangement`) both build a list of events and hand it to
:func:`render_events`, which applies swing and dispatches each event onto a
:class:`midiout.MidiOut`.
"""
from __future__ import annotations

import math

from musicgen.midiout import MidiOut

__all__ = ["apply_swing", "render_events"]

_EVENT_PRIORITY = {
    "tempo": 0, "program": 1, "cc": 1, "voice": 2, "chord": 3, "densechord": 3,
    "drum": 4,
}


def _swing_time(t: float, s: float) -> float:
    """Warp a beat position ``t`` for a swing amount ``s`` (0 = straight).

    Each beat is split at its midpoint into two eighths; the on-beat eighth is
    stretched by ``(1 + s)`` and the off-beat compressed by ``(1 - s)``, so the
    "and" is delayed toward the back of the beat while beat boundaries (whole
    numbers) stay put. At ``s = 0.5`` the off-beat lands on the triplet (0.75).
    """
    b = math.floor(t)
    f = t - b
    if f < 0.5:
        return b + f * (1.0 + s)
    return b + 0.5 * (1.0 + s) + (f - 0.5) * (1.0 - s)


def apply_swing(events: list, s: float) -> list:
    """Return ``events`` with every start (and end, to keep durations honest)
    warped by :func:`_swing_time`. A no-op when ``s`` is zero."""
    if not s:
        return events
    out = []
    for kind, when, dur, payload in events:
        w0 = _swing_time(when, s)
        w1 = _swing_time(when + dur, s)
        out.append((kind, w0, max(0.0, w1 - w0), payload))
    return out


def render_events(midi: MidiOut,
                  events: list,
                  intensity_at=None) -> tuple[float, float, float]:
    """Dispatch a time-sorted event stream onto a MidiOut. Handles every event
    kind (tempo, program, cc, voice, chord, densechord, drum). Returns the
    final (chord_cursor, drum_cursor, voice_max) so the caller can flush to
    the end. A ``cc`` event is ``(voice_or_"drums", control, value)`` — a
    control-change (e.g. CC91 reverb, CC93 chorus) at that voice's/the drum
    channel's beat offset, the per-section mix/FX knob.

    Shared by the flat render and the arrangement renderer — one dispatch loop
    instead of several copies.

    `intensity_at(when_beats)` (default: constant 1.0) scales each event's
    base velocity — chord/voice base 78 -> `78 * intensity`, dense-chord base
    74 similarly, and drum hits via `MidiOut.drums_block`'s `vel_scale`. This
    is how a section's `dynamics.intensity` reaches the actual note-on
    velocities without every render path needing to know about dynamics.
    """
    events = apply_swing(events, getattr(midi, "swing", 0.0))
    t_ch = 0.0
    t_dr = 0.0
    voice_max = 0.0
    for kind, when, dur, payload in sorted(
            events, key=lambda e: (e[1], _EVENT_PRIORITY.get(e[0], 9))):
        intensity = intensity_at(when) if intensity_at else 1.0
        if kind == "voice":
            voice, note = payload
            midi.play_voice_note(voice, note, when, dur, base=round(78 * intensity))
            voice_max = max(voice_max, when + dur)
        elif kind == "chord":
            if when > t_ch:
                midi.advance_ch(when - t_ch)
                t_ch = when
            if when > t_dr:
                midi.advance_dr(when - t_dr)
                t_dr = when
            midi.chord_block(payload, dur, when, base=round(78 * intensity))
            t_ch += dur
        elif kind == "densechord":
            if when > t_ch:
                midi.advance_ch(when - t_ch)
                t_ch = when
            midi.dense_block(payload, dur, when, base=round(74 * intensity))
            t_ch += dur
        elif kind == "drum":
            if when > t_dr:
                midi.advance_dr(when - t_dr)
                t_dr = when
            midi.drums_block(payload, dur, when, vel_scale=intensity)
            t_dr += dur
        elif kind == "tempo":
            midi.set_tempo_at(payload, when)
        elif kind == "program":
            voice, prog = payload
            midi.program_change_at(voice, prog, when)
        elif kind == "cc":
            voice, control, value = payload
            if voice == "drums":
                midi.drum_control_change_at(control, value, when)
            else:
                midi.control_change_at(voice, control, value, when)
    return t_ch, t_dr, voice_max
