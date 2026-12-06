"""results: what a generation returns (GenerationResult, TrackInfo,
ValidationResult) and the ResultSerializer that builds them from MIDI: the
per-track summary, and the note-density envelope behind the waveform."""

import io

import mido
import pytest

from musicgen.midiout import MidiOut
from musicgen.web.results import (
    GenerationResult, ResultSerializer, TrackInfo, ValidationResult, envelope_from_bytes,
    result_from_bytes, result_from_midi)


def midi_bytes(*tracks, tempo=500_000):
    """A type-1 file: a tempo track, then one track per list of messages."""
    mid = mido.MidiFile(ticks_per_beat=480)
    mid.tracks.append(mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=tempo)]))
    for msgs in tracks:
        mid.tracks.append(mido.MidiTrack(msgs))
    buf = io.BytesIO()
    mid.save(file=buf)
    return buf.getvalue()


def note(n, ch=0, vel=100, at=0, length=480):
    return [mido.Message("note_on", note=n, velocity=vel, channel=ch, time=at),
            mido.Message("note_off", note=n, velocity=0, channel=ch, time=length)]


def load(data):
    return mido.MidiFile(file=io.BytesIO(data))


# --- track summaries ------------------------------------------------------------

class TestTrackInfos:
    def test_one_entry_per_track_with_its_name_program_channel_and_notes(self):
        data = midi_bytes(
            [mido.MetaMessage("track_name", name="lead"),
             mido.Message("program_change", program=73, channel=1), *note(60, 1), *note(62, 1)],
            [*note(36, 9)])
        assert ResultSerializer().track_infos(load(data)) == [
            TrackInfo(1, "lead", 73, 1, 2), TrackInfo(2, "drums", None, 9, 1)]

    def test_the_meta_only_tempo_track_is_skipped(self):
        assert [t.index for t in ResultSerializer().track_infos(load(midi_bytes(note(60))))] == [1]

    def test_unnamed_tracks_are_named_by_channel(self):
        data = midi_bytes(note(60, 0), note(55, 1), note(36, 9))
        assert [t.name for t in ResultSerializer().track_infos(load(data))] == \
            ["soprano", "alto", "drums"]

    def test_a_lone_harmony_track_is_the_ensemble(self):
        # dense/merged mode puts all harmony on channel 0, which isn't the soprano
        data = midi_bytes(note(60, 0), note(36, 9))
        assert [t.name for t in ResultSerializer().track_infos(load(data))] == \
            ["ensemble", "drums"]

    @pytest.mark.parametrize("channel, name", [
        (None, None), (9, "drums"), (0, "soprano"), (3, "bass"), (12, "ch12")])
    def test_channel_names(self, channel, name):
        assert ResultSerializer.channel_name(channel) == name


# --- the envelope -----------------------------------------------------------------

class TestEnvelope:
    def test_buckets_hold_velocity_relative_to_the_peak(self):
        # 120 bpm: beat 0 at 0 s, beat 2 at 1 s; 2 s in 4 buckets
        data = midi_bytes([*note(60, vel=100), *note(62, vel=50, at=480)])
        assert envelope_from_bytes(data, 2.0, buckets=4) == [1.0, 0.0, 0.5, 0.0]

    def test_time_follows_the_tempo_map(self):
        data = midi_bytes([*note(60, at=480)], tempo=1_000_000)  # 60 bpm: beat 1 at 1 s
        assert envelope_from_bytes(data, 2.0, buckets=2) == [0.0, 1.0]

    def test_notes_past_the_end_land_in_the_last_bucket(self):
        assert envelope_from_bytes(midi_bytes([*note(60, at=4800)]), 1.0, buckets=3) == \
            [0.0, 0.0, 1.0]

    def test_silence_is_all_zero(self):
        assert envelope_from_bytes(midi_bytes([]), 2.0, buckets=3) == [0.0, 0.0, 0.0]

    @pytest.mark.parametrize("duration, buckets, expected", [
        (0.0, 60, [0.0] * 60), (-1.0, 2, [0.0, 0.0]), (2.0, 0, []), (2.0, -1, [])])
    def test_no_duration_or_no_buckets(self, duration, buckets, expected):
        assert envelope_from_bytes(midi_bytes(note(60)), duration, buckets) == expected


# --- assembling a result ----------------------------------------------------------

class TestResults:
    def test_from_bytes_reads_the_duration_from_the_file(self):
        r = result_from_bytes(midi_bytes(note(60, length=960)), "song")  # 2 beats at 120
        assert (r.mode, r.duration_seconds) == ("song", pytest.approx(1.0))
        assert r.tracks == [TrackInfo(1, "ensemble", None, 0, 1)]
        assert len(r.envelope) == 60 and r.envelope[0] == 1.0

    def test_from_a_live_midiout(self):
        midi = MidiOut(bpm=120)
        midi.chord_block((72, 67, 64, 48), beats=1.0, when_beats=0.0)
        r = result_from_midi(midi, 4.0, "progression")
        assert r.midi == midi.to_bytes()
        assert (r.duration_seconds, r.mode, r.warnings) == (4.0, "progression", [])
        assert r.tracks == ResultSerializer().track_infos(midi.mid)
        assert sum(t.notes for t in r.tracks) == 4

    def test_as_dict_is_everything_but_the_midi(self):
        r = GenerationResult(b"MThd", [TrackInfo(0, "bass", 32, 3, 5)], 2.0, "song",
                             warnings=["w"], envelope=[1.0])
        assert r.as_dict() == {
            "tracks": [{"index": 0, "name": "bass", "program": 32, "channel": 3, "notes": 5}],
            "duration_seconds": 2.0, "mode": "song", "warnings": ["w"], "envelope": [1.0]}

    def test_a_validation_result(self):
        assert ValidationResult(ok=False, error="bad", suggestion="fix",
                                error_type="invalid_chord").as_dict() == {
            "ok": False, "error": "bad", "suggestion": "fix", "error_type": "invalid_chord"}
