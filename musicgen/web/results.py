# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""What a generation returns: the result types the web API hands back
(:class:`GenerationResult`, :class:`TrackInfo`, :class:`ValidationResult`)
and the :class:`ResultSerializer` that builds them from rendered MIDI.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import mido

from musicgen.notes import DRUM_CH, VOICE_ORDER


@dataclass
class TrackInfo:
    index: int
    name: str | None
    program: int | None
    channel: int | None
    notes: int

    def as_dict(self) -> dict:
        return {
            "index": self.index, "name": self.name, "program": self.program,
            "channel": self.channel, "notes": self.notes,
        }


@dataclass
class GenerationResult:
    midi: bytes
    tracks: list[TrackInfo]
    duration_seconds: float
    mode: str
    warnings: list[str] = field(default_factory=list)
    envelope: list[float] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "tracks": [t.as_dict() for t in self.tracks],
            "duration_seconds": self.duration_seconds,
            "mode": self.mode,
            "warnings": self.warnings,
            "envelope": self.envelope,
        }


@dataclass
class ValidationResult:
    ok: bool
    error: str | None = None
    suggestion: str | None = None
    error_type: str | None = None

    def as_dict(self) -> dict:
        return {"ok": self.ok, "error": self.error,
                "suggestion": self.suggestion, "error_type": self.error_type}



class ResultSerializer:
    """Converts the engine's internal structures into the API's DTOs.

    Everything the web layer renders about a take comes through here: the
    per-track summaries (:meth:`track_infos`), the note-density envelope
    (:meth:`envelope_from_bytes`), and the assembled
    :class:`GenerationResult` (:meth:`result` from a live ``MidiOut``,
    :meth:`result_from_bytes` from rendered bytes, e.g. the song path).
    """

    @staticmethod
    def channel_name(channel: int | None) -> str | None:
        if channel is None:
            return None
        if channel == DRUM_CH:
            return "drums"
        order = VOICE_ORDER
        if 0 <= channel < len(order):
            return order[channel]
        return f"ch{channel}"

    def track_infos(self, midifile) -> list[TrackInfo]:
        infos: list[TrackInfo] = []
        for i, track in enumerate(midifile.tracks):
            name = program = channel = None
            notes = 0
            for msg in track:
                if msg.type == "track_name":
                    name = msg.name
                elif msg.type == "program_change":
                    program = msg.program
                    if channel is None:
                        channel = msg.channel
                elif msg.type == "note_on" and msg.velocity > 0:
                    notes += 1
                    if channel is None:
                        channel = msg.channel
            if notes == 0 and program is None and name is None:
                continue  # skip the tempo/meta-only track
            infos.append(TrackInfo(i, name or self.channel_name(channel),
                                   program, channel, notes))
        # In merged/dense mode the single melodic track sits on channel 0 and
        # would be mislabeled "soprano" — call the lone harmony track
        # "ensemble" instead.
        melodic = [t for t in infos if t.name != "drums"]
        if len(melodic) == 1 and melodic[0].name in VOICE_ORDER:
            melodic[0].name = "ensemble"
        return infos

    @staticmethod
    def envelope_from_bytes(data: bytes, duration: float,
                            buckets: int = 60) -> list[float]:
        """A coarse, time-bucketed note-density envelope (0..1 per bucket) for
        a lightweight "waveform" visual in the webapp (webapp-ui-design.md's
        waveform display, still missing as of ui-ux-roadmap.md Thread C).

        Computed here via ``mido``'s tempo-aware absolute timing (iterating a
        ``MidiFile`` merges tracks and converts tick deltas to seconds using
        the tempo map) rather than re-parsed client-side — MIDI tick/tempo
        math is easy to get subtly wrong in a hand-rolled parser, and this
        project already trusts mido elsewhere (tests, MidiOut).
        """
        if duration <= 0 or buckets <= 0:
            return [0.0] * max(buckets, 0)
        mid = mido.MidiFile(file=io.BytesIO(data))
        counts = [0.0] * buckets
        t = 0.0
        for msg in mid:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                idx = min(buckets - 1, max(0, int((t / duration) * buckets)))
                counts[idx] += msg.velocity
        peak = max(counts) or 1.0
        return [round(c / peak, 3) for c in counts]

    def result(self, midi, duration: float, mode: str) -> GenerationResult:
        """Assemble a GenerationResult from a live ``MidiOut``."""
        data = midi.to_bytes()
        return GenerationResult(
            midi=data,
            tracks=self.track_infos(midi.mid),
            duration_seconds=duration,
            mode=mode,
            envelope=self.envelope_from_bytes(data, duration),
        )

    def result_from_bytes(self, data: bytes, mode: str) -> GenerationResult:
        """Assemble a GenerationResult from already-rendered MIDI bytes
        (duration read from the file's own tempo map)."""
        mid = mido.MidiFile(file=io.BytesIO(data))
        duration = float(mid.length)
        return GenerationResult(
            data, self.track_infos(mid), duration, mode,
            envelope=self.envelope_from_bytes(data, duration))


_SERIALIZER = ResultSerializer()


def result_from_midi(midi, duration: float, mode: str) -> GenerationResult:
    """A GenerationResult from a live ``MidiOut``. See :meth:`ResultSerializer.result`."""
    return _SERIALIZER.result(midi, duration, mode)


def result_from_bytes(data: bytes, mode: str) -> GenerationResult:
    """A GenerationResult from rendered MIDI bytes. See
    :meth:`ResultSerializer.result_from_bytes`."""
    return _SERIALIZER.result_from_bytes(data, mode)


def envelope_from_bytes(data: bytes, duration: float, buckets: int = 60) -> list[float]:
    """Note-density envelope for the webapp's waveform visual. See
    :meth:`ResultSerializer.envelope_from_bytes`."""
    return _SERIALIZER.envelope_from_bytes(data, duration, buckets)
