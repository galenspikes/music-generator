"""MIDI writer: the :class:`MidiOut` track/event serializer.

Wraps :mod:`mido` to accumulate chord/voice and drum events on a tempo-mapped
timeline (optionally split into per-voice stems), apply velocity humanisation,
and save a Type-1 MIDI file. Depends on :mod:`musicgen.notes` (channels, voice order)
and :mod:`musicgen.percussion.tokens` (:class:`PercHit`).
"""
import copy
import os
import random
import re
from collections.abc import Sequence

from mido import Message, MidiFile, MidiTrack, MetaMessage, bpm2tempo

from musicgen.notes import (
    CHORD_CH, DRUM_CH, DRUM_VOLUME, LAYER_CHANNELS, LEAD_CH, MIX_PARTS, VOICE_ORDER,
    VOICE_VOLUME)
from musicgen.percussion.tokens import PercHit

__all__ = ["MidiOut", "VOICE_PAN_POS", "starting_mix", "stem_name", "voice_pan"]

# Stereo placement per SATB voice, as a fraction of the pan_spread (−1 = hard
# left, +1 = hard right). Soprano/bass are pushed widest, alto/tenor sit inside;
# scaled by ``pan_spread`` (0 keeps everyone centred). See the ``pan_spread``
# setting.
VOICE_PAN_POS = {"soprano": 1.0, "alto": 0.4, "tenor": -0.4, "bass": -1.0}


def voice_pan(voice: str, pan_spread: float) -> int:
    """Where ``pan_spread`` puts a part, as a pan value (0 left, 64 centre, 127 right)."""
    pan = VOICE_PAN_POS.get(voice, 0.0) * max(0.0, min(1.0, float(pan_spread or 0.0)))
    return max(0, min(127, round(64 + pan * 63)))


def stem_name(part: str) -> str:
    """A part's name as it goes in a stem's file name: letters, digits and dashes."""
    return re.sub(r"[^\w-]+", "-", part.strip()).strip("-") or "layer"


def starting_mix(pan_spread: float = 0.0) -> dict[str, dict[str, int]]:
    """Where each part of the mix starts before a song sets it: the volume every
    track is given, the pan ``pan_spread`` gives it, and no reverb or chorus (the
    synth's own start: an unset send plays as 0)."""
    return {part: {"vol": DRUM_VOLUME if part == "drums" else VOICE_VOLUME,
                   "pan": voice_pan(part, pan_spread), "reverb": 0, "chorus": 0}
            for part in MIX_PARTS}

# How hard each drum is struck before dynamics and velocity mode, by GM note
# (80 for any other).
DRUM_BASE_VELOCITY = {
    36: 100,  # kick
    38: 96,   # snare
    42: 78,   # closed hi-hat
    46: 104,  # open hi-hat
    49: 112,  # crash
    56: 118,  # cowbell
    47: 96,   # mid tom
    39: 102,  # clap
    37: 100,  # side stick
}


def _pulse(when_beats: float | None) -> int:
    """Human touch's accent: a note on the beat is a little louder than one between
    beats, and no beat is stronger than another. Any meter, and any stronger accent,
    comes from what the song writes (``[vel+N]``), not from a bar built in here."""
    when = when_beats or 0.0
    return 3 if abs(when - round(when)) < 0.01 else 0


class MidiOut:

    STEM_VOICES = VOICE_ORDER

    def __init__(self,
                 bpm: int,
                 fname: str | None = None,
                 tpb: int = 480,
                 vel_mode_chords: str = "uniform",
                 vel_mode_drums: str = "uniform",
                 split_stems: bool = False,
                 pan_spread: float = 0.0,
                 with_lead: bool = False,
                 rng=None,
                 layers: Sequence[tuple[str, bool]] = (),
                 part_rngs: dict | None = None) -> None:
        """Set up the Type-1 MIDI file and its track layout.

        Two layouts, chosen by ``split_stems``:

        - merged (default): one chord track + one drum track; all melodic
          voices share channel 0 (per-voice instruments are impossible);
        - split stems: one track/channel per SATB voice (plus an optional
          5th "lead" voice on LEAD_CH when ``with_lead``), then the drum
          track — required for per-voice programs, panning, and stems.

        Each melodic track gets tempo + volume/expression CCs at time 0,
        and pan CCs when ``pan_spread`` > 0 (0 = mono, 1 = widest, per
        VOICE_PAN_POS). ``vel_mode_chords``/``vel_mode_drums`` pick the
        velocity humanisation ('uniform', 'random', 'human'). ``fname`` is
        the default save path — save() accepts an explicit one too.

        Example::

            out = MidiOut(bpm=96, split_stems=True, pan_spread=0.6)
            out.chord_block((72, 67, 60, 48), beats=4.0, when_beats=0.0)
            out.save("take1.mid")

        ``rng`` is the randomness source for velocity humanisation and
        per-hit probability (any random.Random-like object); it defaults to
        the global ``random`` module, so seeded CLI behaviour is unchanged.

        ``layers`` are a song's layers, ``(name, is_drums)`` in the song's order,
        each on a track of its own after the drums: a melodic layer on the next of
        :data:`LAYER_CHANNELS`, a drum layer on the drum channel. A part named in
        ``part_rngs`` draws its touch from that source instead of ``rng``, so
        adding a layer leaves every other part's touch as it was.
        """
        self.bpm = bpm
        self._rng = rng or random
        self.fname = fname
        self.tpb = tpb
        self.vel_mode_chords = (vel_mode_chords or "uniform").lower()
        self.vel_mode_drums = (vel_mode_drums or "uniform").lower()
        self.split_stems = bool(split_stems)
        # Optional 5th melodic voice ("lead") on its own channel (LEAD_CH),
        # registered in chord_tracks like the SATB voices so per-voice notes,
        # program changes, mix CCs, and stems all work on it unchanged.
        # Needs split stems (a merged ensemble has no per-voice channels).
        self.with_lead = bool(with_lead) and self.split_stems
        # Stereo spread of the SATB voices (0 = mono/centred, 1 = widest).
        self.pan_spread = max(0.0, min(1.0, float(pan_spread or 0.0)))

        self.mid = MidiFile(type=1, ticks_per_beat=self.tpb)
        self.chord_tracks: dict[str, MidiTrack] = {}
        self.chord_channels: dict[str, int] = {}
        self.active_ch: dict[str, set[int]] = {}
        # How far each track is written, in ticks. Every write goes from here to
        # the tick of its own beat, so rounding never adds up over a piece.
        self.voice_positions: dict[str, int] = {}
        # The drum tracks: the drums', then each drum layer's, all on DRUM_CH.
        self.drum_tracks: dict[str, MidiTrack] = {}
        self.drum_positions: dict[str, int] = {}
        self.active_drums: dict[str, set[int]] = {}
        self.part_rngs = dict(part_rngs or {})
        # A part's mix as it moves (a path), on a track of its own, so that it moves
        # under the notes it holds: made when first asked for (see automate_at).
        self.automation: dict[str, MidiTrack] = {}
        self.automation_positions: dict[str, int] = {}

        tempo = bpm2tempo(self.bpm)

        if self.split_stems:
            voice_channels = [(voice, idx)
                              for idx, voice in enumerate(self.STEM_VOICES)]
            if self.with_lead:
                voice_channels.append(("lead", LEAD_CH))
            for voice, channel in voice_channels:
                track = MidiTrack()
                self.mid.tracks.append(track)
                self.chord_tracks[voice] = track
                self.chord_channels[voice] = channel
                self.active_ch[voice] = set()
                self.voice_positions[voice] = 0
                track.append(MetaMessage('set_tempo', tempo=tempo, time=0))
                track.append(
                    Message('control_change',
                            control=7,
                            value=VOICE_VOLUME,
                            channel=channel,
                            time=0))
                track.append(
                    Message('control_change',
                            control=11,
                            value=110,
                            channel=channel,
                            time=0))
                if self.pan_spread > 0.0:
                    track.append(
                        Message('control_change',
                                control=10,
                                value=voice_pan(voice, self.pan_spread),
                                channel=channel,
                                time=0))
        else:
            track = MidiTrack()
            self.mid.tracks.append(track)
            self.chord_tracks["ensemble"] = track
            self.chord_channels["ensemble"] = CHORD_CH
            self.active_ch["ensemble"] = set()
            self.voice_positions["ensemble"] = 0
            track.append(MetaMessage('set_tempo', tempo=tempo, time=0))
            track.append(
                Message('control_change',
                        control=7,
                        value=VOICE_VOLUME,
                        channel=CHORD_CH,
                        time=0))
            track.append(
                Message('control_change',
                        control=11,
                        value=110,
                        channel=CHORD_CH,
                        time=0))

        # expose primary chord track for legacy accessors
        self.tr_ch = next(iter(self.chord_tracks.values()))

        self.tr_dr = self._add_drum_track("drums")  # drums (CH10)
        self.tr_dr.append(MetaMessage('set_tempo', tempo=tempo, time=0))
        self.tr_dr.append(
            Message('control_change',
                    control=7,
                    value=DRUM_VOLUME,
                    channel=DRUM_CH,
                    time=0))
        self.tr_dr.append(
            Message('control_change',
                    control=11,
                    value=120,
                    channel=DRUM_CH,
                    time=0))
        # harmless on ch10:
        self.tr_dr.append(
            Message('program_change', program=0, channel=DRUM_CH, time=0))

        melodic = [name for name, is_drums in layers if not is_drums]
        if len(melodic) > len(LAYER_CHANNELS):
            raise ValueError(f"{len(melodic)} melodic layers, but only "
                             f"{len(LAYER_CHANNELS)} channels are free for them")
        for name, channel in zip(melodic, LAYER_CHANNELS):
            track = MidiTrack()
            self.mid.tracks.append(track)
            self.chord_tracks[name] = track
            self.chord_channels[name] = channel
            self.active_ch[name] = set()
            self.voice_positions[name] = 0
            track.append(MetaMessage('track_name', name=name, time=0))
            track.append(MetaMessage('set_tempo', tempo=tempo, time=0))
            track.append(Message('control_change', control=7, value=VOICE_VOLUME,
                                 channel=channel, time=0))
            track.append(Message('control_change', control=11, value=110,
                                 channel=channel, time=0))
        for name, is_drums in layers:
            if is_drums:
                self._add_drum_track(name).extend([
                    MetaMessage('track_name', name=name, time=0),
                    MetaMessage('set_tempo', tempo=tempo, time=0)])

        # Dedicated conductor track for a tempo map (set_tempo changes mid-piece,
        # e.g. per-section tempo in arrangements). Kept separate from note tracks
        # so it never interferes with their cursors.
        self.tr_meta = MidiTrack()
        self.mid.tracks.insert(0, self.tr_meta)
        self.meta_pos = 0
        self.tr_meta.append(MetaMessage('set_tempo', tempo=tempo, time=0))

    def _add_drum_track(self, part: str) -> MidiTrack:
        track = MidiTrack()
        self.mid.tracks.append(track)
        self.drum_tracks[part] = track
        self.drum_positions[part] = 0
        self.active_drums[part] = set()
        return track

    @property
    def dr_position(self) -> int:
        """How far the drums' track is written, in ticks."""
        return self.drum_positions["drums"]

    def _rng_for(self, part: str):
        return self.part_rngs.get(part, self._rng)

    def _chord_track_items(self) -> list[tuple[str, MidiTrack]]:
        return list(self.chord_tracks.items())

    def ticks(self, beats: float) -> int:
        return int(round(beats * self.tpb))

    def _seek_meta(self, when_beats: float) -> None:
        delta = self.ticks(when_beats) - self.meta_pos
        if delta > 0:
            self.tr_meta.append(MetaMessage('text', text='', time=delta))
            self.meta_pos += delta

    def set_tempo_at(self, bpm: float, when_beats: float = 0.0) -> None:
        """Insert a tempo change at a beat offset (builds a tempo map). A tempo on its
        way somewhere (a path) can be between whole beats per minute."""
        self._seek_meta(when_beats)
        self.tr_meta.append(MetaMessage('set_tempo', tempo=bpm2tempo(bpm), time=0))

    def program_change_at(self,
                          voice: str,
                          program: int,
                          when_beats: float,
                          bank_msb: int = 0,
                          bank_lsb: int = 0) -> None:
        """Change a voice's program mid-track at a beat offset (re-orchestrate
        at section boundaries). Requires split stems (per-voice channels)."""
        if voice not in self.chord_tracks:
            return
        track = self.chord_tracks[voice]
        channel = self.chord_channels[voice]
        self._seek_voice(voice, when_beats)
        track.append(
            Message('control_change', control=0, value=bank_msb,
                    channel=channel, time=0))
        track.append(
            Message('control_change', control=32, value=bank_lsb,
                    channel=channel, time=0))
        track.append(
            Message('program_change', program=program, channel=channel,
                    time=0))

    def control_change_at(self,
                          voice: str,
                          control: int,
                          value: int,
                          when_beats: float) -> None:
        """Send a control-change (e.g. CC91 reverb send, CC93 chorus send) on
        a voice's channel at a beat offset — the per-section mix/FX knob.
        Requires split stems (per-voice channels), like `program_change_at`.
        """
        if voice not in self.chord_tracks:
            return
        track = self.chord_tracks[voice]
        channel = self.chord_channels[voice]
        self._seek_voice(voice, when_beats)
        track.append(
            Message('control_change', control=control,
                    value=max(0, min(127, int(value))), channel=channel,
                    time=0))

    def automate_at(self, part: str, control: int, value: int, when_beats: float) -> None:
        """A control change on ``part``'s channel (a voice's, the lead's, a layer's, or
        ``"drums"``) on the part's automation track, which holds nothing else: so it
        lands at its beat even under a note the part holds."""
        channel = DRUM_CH if part == "drums" else self.chord_channels.get(part)
        if channel is None:
            return
        if part not in self.automation:
            self.automation[part] = MidiTrack()
            self.mid.tracks.append(self.automation[part])
            self.automation_positions[part] = 0
        delta = max(0, self.ticks(when_beats) - self.automation_positions[part])
        self.automation_positions[part] += delta
        self.automation[part].append(Message(
            'control_change', control=control, value=max(0, min(127, int(value))),
            channel=channel, time=delta))

    def drum_control_change_at(self,
                               control: int,
                               value: int,
                               when_beats: float) -> None:
        """Send a control-change on the drum channel at a beat offset (the
        percussion side of `control_change_at`)."""
        self._seek_drums(when_beats)
        self.tr_dr.append(
            Message('control_change', control=control,
                    value=max(0, min(127, int(value))), channel=DRUM_CH,
                    time=0))

    def _seek_voice(self, voice: str, when_beats: float) -> None:
        """Move a voice's track forward to ``when_beats`` (never back)."""
        delta = self.ticks(when_beats) - self.voice_positions[voice]
        if delta > 0:
            self.chord_tracks[voice].append(MetaMessage('text', text='', time=delta))
            self.voice_positions[voice] += delta

    def _hold_voice(self, voice: str, until_beats: float) -> int:
        """The ticks from where a voice's track is to ``until_beats`` (at least
        one, so a note always sounds); the track is then written that far."""
        delta = max(1, self.ticks(until_beats) - self.voice_positions[voice])
        self.voice_positions[voice] += delta
        return delta

    def _seek_drums(self, when_beats: float, part: str = "drums") -> None:
        """:meth:`_seek_voice` for a drum track."""
        delta = self.ticks(when_beats) - self.drum_positions[part]
        if delta > 0:
            self.drum_tracks[part].append(MetaMessage('text', text='', time=delta))
            self.drum_positions[part] += delta

    def drum_rest(self, when_beats: float, beats: float, part: str = "drums") -> None:
        """Silence on a drum track from ``when_beats`` for ``beats``."""
        self._seek_drums(when_beats + beats, part)

    @staticmethod
    def _clamp_velocity(val: float) -> int:
        return max(1, min(127, int(round(val))))

    def _compute_chord_velocity(self, when_beats: float, base: int = 78,
                                rng=None) -> int:
        mode = self.vel_mode_chords
        rng = rng or self._rng
        if mode == "random":
            return self._clamp_velocity(base + rng.randint(-36, 38))
        if mode == "human":
            accent = _pulse(when_beats)
            jitter = rng.randint(-5, 5)
            return self._clamp_velocity(base + accent + jitter)
        return self._clamp_velocity(base)

    def play_voice_note(self,
                        voice: str,
                        note: int,
                        start_beats: float,
                        duration: float,
                        base: int = 78) -> None:
        if duration <= 0.0:
            return
        if voice not in self.chord_tracks:
            return
        velocity = self._compute_chord_velocity(start_beats, base, self._rng_for(voice))
        self._seek_voice(voice, start_beats)
        track = self.chord_tracks[voice]
        channel = self.chord_channels[voice]
        track.append(
            Message('note_on',
                    note=note,
                    velocity=velocity,
                    channel=channel,
                    time=0))
        self.active_ch[voice].add(note)
        track.append(
            Message('note_off',
                    note=note,
                    velocity=0,
                    channel=channel,
                    time=self._hold_voice(voice, start_beats + duration)))
        self.active_ch[voice].discard(note)

    def _compute_drum_velocity(self,
                               midi_note: int,
                               base: int,
                               when_beats: float,
                               rng=None) -> int:
        mode = self.vel_mode_drums
        rng = rng or self._rng
        if mode == "random":
            return self._clamp_velocity(base + rng.randint(-35, 35))
        if mode == "human":
            accent = _pulse(when_beats)
            if midi_note in (35, 36):  # kicks
                accent += 3
            elif midi_note in (38, 37):  # snares / rim
                accent += 2
            elif midi_note in (42, 46):  # hats
                accent += 1
            jitter = rng.randint(-6, 6)
            return self._clamp_velocity(base + accent + jitter)
        return self._clamp_velocity(base)

    def chord_block(self,
                    notes: tuple[int, int, int, int],
                    beats: float,
                    when_beats: float,
                    base: int = 78) -> None:
        """Sound one four-voice (SATB) chord for ``beats`` at ``when_beats``.

        In split-stems mode each voice's note goes to its own track/channel
        (via play_voice_note, so per-voice programs apply); merged mode
        writes all four notes as a block on the single "ensemble" track.
        ``base`` is the pre-humanisation velocity — the actual strike
        velocity comes from ``vel_mode_chords``.

        Example::

            out = MidiOut(bpm=120)
            out.chord_block((72, 67, 64, 48), beats=2.0, when_beats=0.0)
            out.chord_block((74, 69, 65, 50), beats=2.0, when_beats=2.0)
        """
        vel = self._compute_chord_velocity(when_beats, base)
        s, a, t, b = notes
        if self.split_stems:
            voice_to_note = {
                "soprano": s,
                "alto": a,
                "tenor": t,
                "bass": b,
            }
            for voice, note in voice_to_note.items():
                self.play_voice_note(voice, note, when_beats, beats, base)
        else:
            track_key = "ensemble"
            track = self.chord_tracks[track_key]
            channel = self.chord_channels[track_key]
            self._seek_voice(track_key, when_beats)
            for note in (s, a, t, b):
                track.append(
                    Message('note_on',
                            note=note,
                            velocity=vel,
                            channel=channel,
                            time=0))
                self.active_ch[track_key].add(note)
            track.append(
                Message('note_off',
                        note=s,
                        velocity=0,
                        channel=channel,
                        time=self._hold_voice(track_key, when_beats + beats)))
            self.active_ch[track_key].discard(s)
            for n in (a, t, b):
                track.append(
                    Message('note_off',
                            note=n,
                            velocity=0,
                            channel=channel,
                            time=0))
                self.active_ch[track_key].discard(n)

    def dense_block(self,
                    notes: list[int],
                    beats: float,
                    when_beats: float,
                    base: int = 74,
                    voices: Sequence[str] = VOICE_ORDER) -> None:
        """Sound a chord of any size (``--voicing dense``), at one velocity.

        Merged mode writes it on the "ensemble" track. With split stems it is
        shared out among ``voices`` (high to low): the lowest note to the lowest
        voice, and the rest upwards, as evenly as they go.
        """
        notes = sorted({int(n) for n in notes})
        if not self.split_stems:
            parts = {"ensemble": notes}
        else:
            *upper, lowest = voices
            parts = {lowest: notes[:1]}
            for i, voice in enumerate(reversed(upper)):
                parts[voice] = notes[1:][i * (len(notes) - 1) // len(upper):
                                         (i + 1) * (len(notes) - 1) // len(upper)]
            parts = {voice: part for voice, part in parts.items() if part}
        vel = self._compute_chord_velocity(when_beats, base) if notes else 0
        for key, part in parts.items():
            self._seek_voice(key, when_beats)
            channel, track = self.chord_channels[key], self.chord_tracks[key]
            for note in part:
                track.append(Message('note_on', note=note, velocity=vel,
                                     channel=channel, time=0))
            for i, note in enumerate(part):
                track.append(Message('note_off', note=note, velocity=0, channel=channel,
                                     time=0 if i else self._hold_voice(
                                         key, when_beats + beats)))

    def drums_block(
            self,
            hits: list[PercHit],
            beats: float,
            when_beats: float,
            vel_scale: float = 1.0,
            part: str = "drums") -> None:
        """Schedule one percussion-token's worth of drum hits on a drum track
        (``part``: the drums', or a drum layer's).

        ``hits`` is the parsed token payload (:func:`percussion.parse_single_token`);
        an empty list is a rest — the drum cursor still advances by ``beats``.
        Per-hit fields are honoured here: ``probability`` (chance the hit
        plays), ``vel_offset``, ``timing_offset`` (push/pull in beats), and
        ``flam`` (a grace hit that many beats later). Each note starts from its
        :data:`DRUM_BASE_VELOCITY`, scaled by ``vel_scale``; final velocities
        come from ``vel_mode_drums``.

        Example::

            beats, hits = parse_single_token("qbc")   # quarter: kick+snare
            out.drums_block(hits, beats, when_beats=0.0)
        """
        self._seek_drums(when_beats, part)
        rng = self._rng_for(part)
        track, active = self.drum_tracks[part], self.active_drums[part]

        events: list[tuple[float, int, int]] = []

        for hit in hits:
            if rng.random() > hit.probability:
                continue
            note = hit.note
            base = round(DRUM_BASE_VELOCITY.get(note, 80) * vel_scale) + hit.vel_offset
            hit_offset = max(0.0, float(hit.timing_offset))
            if beats > 0.0:
                hit_offset = min(hit_offset, beats)
            vel = self._compute_drum_velocity(note, base, when_beats + hit_offset, rng)
            events.append((hit_offset, note, vel))

            if hit.flam is not None:
                flam_offset = hit_offset + max(0.0, float(hit.flam))
                if beats > 0.0:
                    flam_offset = min(flam_offset, max(0.0, beats))
                flam_base = base - 14
                flam_vel = self._compute_drum_velocity(
                    note, flam_base, when_beats + flam_offset, rng)
                events.append((flam_offset, note, flam_vel))

        if not events:
            self._seek_drums(when_beats + beats, part)
            return

        events.sort(key=lambda item: item[0])

        def strike(note: int, velocity: int, offset: float) -> None:
            delta = max(0, self.ticks(when_beats + offset) - self.drum_positions[part])
            self.drum_positions[part] += delta
            if note in active:  # struck again (a flam): the first hit ends
                track.append(
                    Message('note_off', note=note, velocity=0, channel=DRUM_CH,
                            time=delta))
                delta = 0
            track.append(
                Message('note_on', note=note, velocity=velocity, channel=DRUM_CH,
                        time=delta))
            active.add(note)

        for offset, note, velocity in events:
            strike(note, self._clamp_velocity(velocity), offset)

        # every hit rings to the end of the block, and for a tick at least
        delta = max(1, self.ticks(when_beats + beats) - self.drum_positions[part])
        self.drum_positions[part] += delta
        for i, note in enumerate(sorted(active)):
            track.append(
                Message('note_off', note=note, velocity=0, channel=DRUM_CH,
                        time=0 if i else delta))
            active.discard(note)

    def save(self, path: str | None = None) -> None:
        target = path or self.fname
        if target is None:
            raise ValueError("MidiOut.save() needs a path (none set at init)")
        self.mid.save(target)

    def write_stems(self, base_path: str) -> list[str]:
        """Write each voice (+ drums) as its own standalone MIDI file
        alongside the main render, e.g. `song.mid` -> `song_soprano.mid`,
        `song_bass.mid`, ..., `song_drums.mid` — directly importable into a
        DAW for external mixing. A part that plays no notes gets no file: as a
        WAV it would be silence as long as the take. Requires split stems
        (per-voice channels); a merged ensemble render has nothing to split,
        so this is a no-op. Call after `flush_to_end` so notes are properly
        terminated. Returns the written paths.
        """
        if not self.split_stems:
            return []
        stem_base, ext = os.path.splitext(base_path)
        ext = ext or ".mid"
        paths: list[str] = []
        for name, track in [*self.chord_tracks.items(), *self.drum_tracks.items()]:
            if not any(m.type == "note_on" and m.velocity > 0 for m in track):
                continue
            stem_mid = MidiFile(type=1, ticks_per_beat=self.tpb)
            stem_mid.tracks.append(copy.deepcopy(self.tr_meta))
            stem_mid.tracks.append(copy.deepcopy(track))
            if name in self.automation:
                stem_mid.tracks.append(copy.deepcopy(self.automation[name]))
            path = f"{stem_base}_{stem_name(name)}{ext}"
            stem_mid.save(path)
            paths.append(path)
        return paths

    def to_bytes(self) -> bytes:
        """Serialize the MIDI to an in-memory bytes object (no disk write).

        This is the seam the web API renders through: generation stays in
        memory instead of round-tripping a file through ``output/``.
        """
        import io

        buf = io.BytesIO()
        self.mid.save(file=buf)
        return buf.getvalue()

    def _flush_active_chords(self) -> None:
        for key, notes in self.active_ch.items():
            if not notes:
                continue
            track = self.chord_tracks[key]
            channel = self.chord_channels[key]
            first = True
            for note in list(notes):
                track.append(
                    Message('note_off',
                            note=note,
                            velocity=0,
                            channel=channel,
                            time=1 if first else 0))
                first = False
                notes.discard(note)

    def _flush_active_drums(self) -> None:
        for part, active in self.active_drums.items():
            for i, note in enumerate(list(active)):
                self.drum_tracks[part].append(
                    Message('note_off', note=note, velocity=0, channel=DRUM_CH,
                            time=0 if i else 1))
                active.discard(note)

    def flush_to_end(self, end_beat: float) -> None:
        """Advance every track to end_beat, release notes, and close the MIDI
        streams."""
        for voice in self.chord_tracks.keys():
            self._seek_voice(voice, end_beat)
        for part in self.drum_tracks:
            self._seek_drums(end_beat, part)

        self._flush_active_chords()
        self._flush_active_drums()

        for key, track in self._chord_track_items():
            channel = self.chord_channels[key]
            track.append(
                Message('control_change',
                        control=123,
                        value=0,
                        channel=channel,
                        time=0))
            track.append(
                Message('control_change',
                        control=120,
                        value=0,
                        channel=channel,
                        time=0))
            track.append(MetaMessage('end_of_track', time=0))

        for part, track in self.automation.items():
            track.append(MetaMessage(
                'end_of_track', time=max(0, self.ticks(end_beat) - self.automation_positions[part])))
        for track in self.drum_tracks.values():
            track.append(Message('control_change', control=123, value=0, channel=DRUM_CH,
                                 time=0))
            track.append(Message('control_change', control=120, value=0, channel=DRUM_CH,
                                 time=0))
            track.append(MetaMessage('end_of_track', time=0))
