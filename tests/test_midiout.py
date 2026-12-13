"""MidiOut: track layout, programs and CCs, note scheduling, velocity
humanisation, drums, and writing the file (whole and as stems)."""

import io

import mido
import pytest

from musicgen.midiout import VOICE_PAN_POS, MidiOut
from musicgen.notes import CHORD_CH, DRUM_CH, LEAD_CH
from musicgen.instruments import resolve_instrument
from musicgen.percussion.tokens import PercHit

SATB = ("soprano", "alto", "tenor", "bass")


class StubRng:
    """No jitter (randint → 0), and every hit's probability roll is `roll`."""

    def __init__(self, roll=0.0):
        self.roll = roll

    def randint(self, a, b):
        return 0

    def random(self):
        return self.roll


def msgs(track, kind, **match):
    return [m for m in track if m.type == kind
            and all(getattr(m, k) == v for k, v in match.items())]


def note_ons(track):
    return [m for m in track if m.type == "note_on" and m.velocity > 0]


def absolute(track):
    """(absolute tick, message) for every message of a track."""
    t, out = 0, []
    for m in track:
        t += m.time
        out.append((t, m))
    return out


def programs_by_channel(out):
    """channel → the last program_change on it, across all tracks."""
    pc = {}
    for track in out.mid.tracks:
        for m in msgs(track, "program_change"):
            pc[m.channel] = m.program
    return pc


# --- layout -------------------------------------------------------------------

class TestLayout:
    def test_split_stems_gives_each_satb_voice_its_own_track_and_channel(self):
        out = MidiOut(bpm=120, split_stems=True)
        assert out.chord_channels == {"soprano": 0, "alto": 1, "tenor": 2, "bass": 3}
        # conductor + 4 voices + drums
        assert len(out.mid.tracks) == 6

    def test_merged_layout_is_one_ensemble_track_on_the_chord_channel(self):
        out = MidiOut(bpm=120, split_stems=False)
        assert out.chord_channels == {"ensemble": CHORD_CH}
        assert len(out.mid.tracks) == 3  # conductor, ensemble, drums

    def test_lead_voice_gets_its_own_channel_beside_satb(self):
        out = MidiOut(bpm=120, split_stems=True, with_lead=True)
        assert out.chord_channels["lead"] == LEAD_CH
        assert [out.chord_channels[v] for v in SATB] == [0, 1, 2, 3]

    def test_lead_voice_needs_split_stems(self):
        assert "lead" not in MidiOut(bpm=120, split_stems=True).chord_tracks
        assert "lead" not in MidiOut(bpm=120, split_stems=False, with_lead=True).chord_tracks

    def test_pan_spread_is_clamped(self):
        assert MidiOut(bpm=120, pan_spread=2.0).pan_spread == 1.0
        assert MidiOut(bpm=120, pan_spread=-0.5).pan_spread == 0.0

    def test_pan_spread_places_each_voice_per_voice_pan_pos(self):
        out = MidiOut(bpm=120, split_stems=True, pan_spread=1.0)
        pans = {v: msgs(out.chord_tracks[v], "control_change", control=10)[0].value
                for v in SATB}
        assert pans == {v: round(64 + VOICE_PAN_POS[v] * 63) for v in SATB}
        assert pans["soprano"] == 127 and pans["bass"] == 1

    def test_no_pan_messages_without_pan_spread(self):
        out = MidiOut(bpm=120, split_stems=True)
        assert not any(msgs(t, "control_change", control=10) for t in out.mid.tracks)

    def test_ticks_converts_beats_at_the_resolution(self):
        out = MidiOut(bpm=120, tpb=480)
        assert [out.ticks(b) for b in (0.5, 1.0, 2.0)] == [240, 480, 960]


# --- programs and control changes ---------------------------------------------

class TestPrograms:
    def test_set_program_applies_to_every_voice_but_not_the_drums(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.set_program(4)
        pc = programs_by_channel(out)
        assert [pc[ch] for ch in (0, 1, 2, 3)] == [4, 4, 4, 4]
        assert pc[DRUM_CH] == 0

    def test_set_program_sends_bank_select_first(self):
        out = MidiOut(bpm=120)
        out.set_program(program=5, bank_msb=1, bank_lsb=2)
        track = out.chord_tracks["ensemble"]
        assert msgs(track, "control_change", control=0)[-1].value == 1
        assert msgs(track, "control_change", control=32)[-1].value == 2

    def test_voice_programs_override_only_the_named_voices(self):
        out = MidiOut(bpm=120, split_stems=True)
        saw, strings, bass = (resolve_instrument(n) for n in ("saw", "strings", "bass"))
        out.set_voice_programs({"soprano": saw, "bass": bass}, default_program=strings)
        pc = programs_by_channel(out)
        ch = out.chord_channels
        assert (pc[ch["soprano"]], pc[ch["alto"]], pc[ch["tenor"]], pc[ch["bass"]]) == \
            (saw, strings, strings, bass)

    def test_merged_layout_uses_the_default_program(self):
        out = MidiOut(bpm=120, split_stems=False)
        out.set_voice_programs({"bass": 32}, default_program=4)
        assert programs_by_channel(out)[CHORD_CH] == 4

    def test_program_change_at_lands_at_its_beat(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.play_voice_note("soprano", 72, 0.0, 1.0)
        out.program_change_at("soprano", program=5, when_beats=2.0, bank_msb=1)
        (when, change), = [(t, m) for t, m in absolute(out.chord_tracks["soprano"])
                           if m.type == "program_change"]
        assert (when, change.program, change.channel) == (out.ticks(2.0), 5, 0)

    def test_program_change_at_works_on_the_lead(self):
        out = MidiOut(bpm=120, split_stems=True, with_lead=True)
        out.program_change_at("lead", program=65, when_beats=0.0)
        assert msgs(out.chord_tracks["lead"], "program_change", program=65)

    def test_control_change_at_goes_on_the_voice_channel_and_is_clamped(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.control_change_at("bass", control=91, value=64, when_beats=1.0)
        out.control_change_at("bass", control=93, value=999, when_beats=1.0)
        reverb, = msgs(out.chord_tracks["bass"], "control_change", control=91)
        chorus, = msgs(out.chord_tracks["bass"], "control_change", control=93)
        assert (reverb.value, reverb.channel, chorus.value) == (64, 3, 127)

    def test_unknown_voices_are_ignored(self):
        out = MidiOut(bpm=120, split_stems=True)
        before = [len(t) for t in out.mid.tracks]
        out.program_change_at("nope", program=5, when_beats=0.0)
        out.control_change_at("nope", control=91, value=64, when_beats=0.0)
        out.play_voice_note("nope", 72, 0.0, 1.0)
        assert [len(t) for t in out.mid.tracks] == before

    def test_drum_control_change_at_goes_on_the_drum_channel_at_its_beat(self):
        out = MidiOut(bpm=120)
        out.drum_control_change_at(control=93, value=32, when_beats=2.0)
        (when, cc), = [(t, m) for t, m in absolute(out.tr_dr)
                       if m.type == "control_change" and m.control == 93]
        assert (when, cc.value, cc.channel) == (out.ticks(2.0), 32, DRUM_CH)


# --- tempo and cursors ----------------------------------------------------------

class TestTimeline:
    def test_tempo_changes_build_a_tempo_map_on_the_conductor_track(self):
        out = MidiOut(bpm=120)
        out.set_tempo_at(bpm=140, when_beats=1.0)
        out.set_tempo_at(bpm=100, when_beats=2.0)
        tempos = [(t, round(mido.tempo2bpm(m.tempo))) for t, m in absolute(out.tr_meta)
                  if m.type == "set_tempo"]
        assert tempos == [(0, 120), (480, 140), (960, 100)]

    def test_a_drum_step_lands_at_its_own_beat(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36)], beats=0.5, when_beats=0.0)
        out.drums_block([PercHit(note=38)], beats=0.5, when_beats=2.0)  # a gap
        onsets = [(t, m.note) for t, m in absolute(out.tr_dr) if m.type == "note_on"]
        assert onsets == [(0, 36), (out.ticks(2.0), 38)]
        assert out.dr_position == out.ticks(2.5)

    def test_a_drum_rest_holds_the_track_silent(self):
        out = MidiOut(bpm=120)
        out.drum_rest(1.0, 0.5)      # seeks to beat 1, then rests half a beat
        out.drums_block([PercHit(note=36)], beats=0.5, when_beats=1.5)
        assert out.dr_position == out.ticks(2.0)
        onsets = [t for t, m in absolute(out.tr_dr) if m.type == "note_on"]
        assert onsets == [out.ticks(1.5)]

    def test_every_note_starts_on_the_tick_of_its_own_beat(self):
        # Lengths that aren't whole ticks, as swing and odd steps make them:
        # rounding each one would leave the later notes further and further out.
        step, count = 0.3344, 2000
        out = MidiOut(bpm=120, split_stems=True)
        for i in range(count):
            out.play_voice_note("alto", 67, i * step, step)
            out.dense_block([48], step, i * step, voices=["tenor", "bass"])
            out.set_tempo_at(100, i * step)
            out.drums_block([PercHit(note=36)], step, i * step)
            if i % 10 == 9:  # a crash on a downbeat: no length of its own
                out.drums_block([PercHit(note=49)], 0.0, (i + 1) * step)
        beats = [out.ticks(i * step) for i in range(count)]

        def onsets(track, kind="note_on", **match):
            return [t for t, m in absolute(track) if m.type == kind
                    and all(getattr(m, k) == v for k, v in match.items())]
        assert onsets(out.chord_tracks["alto"]) == beats
        assert onsets(out.chord_tracks["bass"]) == beats
        assert onsets(out.tr_meta, "set_tempo")[1:] == beats
        # (a drum right after a crash waits for the tick that the crash lasts)
        late = [t - beat for t, beat in zip(onsets(out.tr_dr, note=36), beats)]
        assert late == [int(i > 0 and i % 10 == 0) for i in range(count)]


# --- notes ----------------------------------------------------------------------

class TestNotes:
    def test_play_voice_note_writes_note_on_and_off_a_duration_apart(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.play_voice_note("alto", 67, start_beats=1.0, duration=0.5)
        events = [(t, m.type, m.note) for t, m in absolute(out.chord_tracks["alto"])
                  if m.type in ("note_on", "note_off")]
        assert events == [(480, "note_on", 67), (720, "note_off", 67)]
        assert out.voice_positions["alto"] == out.ticks(1.5)

    def test_notes_without_duration_are_skipped(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.play_voice_note("soprano", 72, 0.0, 0.0)
        out.play_voice_note("soprano", 72, 0.0, -1.0)
        assert not note_ons(out.chord_tracks["soprano"])

    def test_lead_notes_play_on_the_lead_channel(self):
        out = MidiOut(bpm=120, split_stems=True, with_lead=True)
        out.play_voice_note("lead", 72, 0.0, 1.0)
        on, = note_ons(out.chord_tracks["lead"])
        assert on.channel == LEAD_CH

    def test_chord_block_with_stems_puts_one_note_on_each_voice(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.chord_block((72, 67, 60, 55), beats=1.0, when_beats=0.0)
        assert {v: [m.note for m in note_ons(out.chord_tracks[v])] for v in SATB} == \
            {"soprano": [72], "alto": [67], "tenor": [60], "bass": [55]}

    def test_chord_block_merged_strikes_all_four_together(self):
        out = MidiOut(bpm=120, split_stems=False)
        out.chord_block((72, 67, 60, 55), beats=1.0, when_beats=1.0, base=90)
        track = out.chord_tracks["ensemble"]
        ons = [(t, m.note, m.velocity) for t, m in absolute(track) if m.type == "note_on"]
        offs = {t for t, m in absolute(track) if m.type == "note_off"}
        assert ons == [(480, n, 90) for n in (72, 67, 60, 55)]
        assert offs == {960}
        assert out.active_ch["ensemble"] == set()

    def test_dense_block_dedupes_notes(self):
        out = MidiOut(bpm=120)
        out.dense_block([60, 64, 67, 64, 71], beats=1.0, when_beats=0.0)
        assert [m.note for m in note_ons(out.chord_tracks["ensemble"])] == [60, 64, 67, 71]

    @pytest.mark.parametrize("notes, voices, shared", [
        ([36, 48, 52, 55, 59, 62, 74], SATB,
         {"bass": [36], "tenor": [48, 52], "alto": [55, 59], "soprano": [62, 74]}),
        ([36, 48, 52, 55, 59], SATB[1:], {"bass": [36], "tenor": [48, 52], "alto": [55, 59]}),
        ([36, 48], SATB, {"bass": [36], "soprano": [48]}),
    ])
    def test_a_dense_block_is_shared_out_between_split_stems(self, notes, voices, shared):
        out = MidiOut(bpm=120, split_stems=True)
        out.dense_block(notes, beats=1.0, when_beats=2.0, voices=voices)
        tracks = out.chord_tracks.items()
        assert {v: [m.note for m in note_ons(t)] for v, t in tracks if note_ons(t)} == shared
        for voice in shared:
            times = {t for t, m in absolute(out.chord_tracks[voice]) if m.type == "note_on"}
            assert times == {960}                                  # all struck together
            assert out.voice_positions[voice] == out.ticks(3.0)

    def test_an_empty_dense_block_plays_nothing(self):
        out = MidiOut(bpm=120)
        out.dense_block([], beats=2.0, when_beats=1.0)
        assert not note_ons(out.chord_tracks["ensemble"])


# --- velocity -------------------------------------------------------------------

class TestVelocity:
    def test_clamp_keeps_velocities_in_midi_range(self):
        clamp = MidiOut._clamp_velocity
        assert [clamp(v) for v in (-10, 0, 1, 64, 127, 128, 200)] == [1, 1, 1, 64, 127, 127, 127]

    @pytest.mark.parametrize("mode", ["uniform", "unknown-mode"])
    def test_uniform_and_unknown_modes_play_the_base(self, mode):
        out = MidiOut(bpm=120, vel_mode_chords=mode, vel_mode_drums=mode)
        assert {out._compute_chord_velocity(b, base=80) for b in (0, 0.5, 1, 2)} == {80}
        assert out._compute_drum_velocity(36, 90, 0.0) == 90

    def test_random_mode_varies_within_range(self):
        import random
        out = MidiOut(bpm=120, vel_mode_chords="random", vel_mode_drums="random",
                      rng=random.Random(7))
        chords = {out._compute_chord_velocity(i * 0.25) for i in range(30)}
        drums = {out._compute_drum_velocity(36, 80, i * 0.25) for i in range(30)}
        assert len(chords) > 1 and len(drums) > 1
        assert all(1 <= v <= 127 for v in chords | drums)

    def test_human_chords_accent_the_downbeat_most_then_beat_3(self):
        out = MidiOut(bpm=120, vel_mode_chords="human", rng=StubRng())
        accents = {b: out._compute_chord_velocity(b, base=70) - 70
                   for b in (0.0, 0.5, 1.0, 2.0, 3.0, 4.0)}
        assert accents == {0.0: 10, 0.5: 0, 1.0: 3, 2.0: 6, 3.0: 3, 4.0: 10}

    def test_human_drums_accent_by_beat_and_by_instrument(self):
        out = MidiOut(bpm=120, vel_mode_drums="human", rng=StubRng())

        def vel(note, beat):
            return out._compute_drum_velocity(note, 70, beat) - 70

        assert [vel(36, b) for b in (0.0, 1.0, 2.0, 0.5)] == [12, 6, 9, 3]  # kick +3
        assert [vel(n, 0.5) for n in (38, 37, 42, 46, 49)] == [2, 2, 1, 1, 0]

    def test_human_mode_shapes_the_written_notes(self):
        out = MidiOut(bpm=120, split_stems=True, vel_mode_chords="human", rng=StubRng())
        out.chord_block((72, 67, 60, 55), beats=1.0, when_beats=0.0)
        out.chord_block((72, 67, 60, 55), beats=1.0, when_beats=1.0)
        assert [m.velocity for m in note_ons(out.chord_tracks["bass"])] == [88, 81]


# --- drums ----------------------------------------------------------------------

def drum_ons(out):
    return [(t, m.note, m.velocity) for t, m in absolute(out.tr_dr)
            if m.type == "note_on" and m.velocity > 1]


class TestDrums:
    def test_each_instrument_has_its_base_velocity(self):
        out = MidiOut(bpm=120)
        notes = (36, 38, 42, 46, 49, 56, 47, 39, 37, 99)
        out.drums_block([PercHit(note=n) for n in notes], beats=1.0, when_beats=0.0)
        assert {n: v for _, n, v in drum_ons(out)} == {
            36: 100, 38: 96, 42: 78, 46: 104, 49: 112, 56: 118, 47: 96, 39: 102,
            37: 100, 99: 80}

    def test_velk_vel_offset_and_vel_scale_shape_the_base(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36, vel_offset=10)], beats=1.0, when_beats=0.0,
                        velk=90, vel_scale=0.5)
        assert drum_ons(out) == [(0, 36, 55)]  # round(90 * 0.5) + 10

    def test_a_hit_plays_only_when_its_probability_roll_allows(self):
        out = MidiOut(bpm=120, rng=StubRng(roll=0.6))
        out.drums_block([PercHit(note=36, probability=0.5), PercHit(note=38, probability=0.7)],
                        beats=1.0, when_beats=0.0)
        assert [n for _, n, _ in drum_ons(out)] == [38]

    def test_a_block_with_no_hits_is_a_rest(self):
        for hits in ([], [PercHit(note=36, probability=0.0)]):
            out = MidiOut(bpm=120, rng=StubRng(roll=0.5))
            out.drums_block(hits, beats=1.0, when_beats=0.0)
            assert drum_ons(out) == []
            assert out.dr_position == out.ticks(1.0)

    def test_hits_are_released_at_the_end_of_the_block(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36), PercHit(note=38)], beats=1.0, when_beats=0.0)
        offs = sorted((t, m.note) for t, m in absolute(out.tr_dr) if m.type == "note_off")
        assert offs == [(480, 36), (480, 38)]
        assert out.active_dr == set() and out.dr_position == out.ticks(1.0)

    def test_timing_offset_lays_the_hit_back_within_its_slot(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=38, timing_offset=0.25)], beats=1.0, when_beats=0.0)
        assert drum_ons(out)[0][0] == out.ticks(0.25)

    @pytest.mark.parametrize("offset, beats, expected", [(10.0, 0.5, 0.5), (-0.2, 1.0, 0.0)])
    def test_timing_offset_is_clamped_to_the_slot(self, offset, beats, expected):
        # Early nudges would cross into the previous slot: they play on the grid.
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=38, timing_offset=offset)], beats=beats, when_beats=0.0)
        assert drum_ons(out)[0][0] == out.ticks(expected)

    def test_flam_is_a_softer_grace_hit_after_the_delayed_main_hit(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36, timing_offset=0.2, flam=0.05)],
                        beats=1.0, when_beats=0.0)
        (t1, _, v1), (t2, _, v2) = drum_ons(out)
        assert (t1, t2) == (out.ticks(0.2), out.ticks(0.25))
        assert v2 == v1 - 14

    def test_the_first_hit_of_a_flam_ends_where_the_second_starts(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=38, flam=0.25), PercHit(note=36)], beats=1.0, when_beats=0.0)
        snare = [(t, m.type) for t, m in absolute(out.tr_dr)
                 if m.type in ("note_on", "note_off") and m.note == 38]
        assert snare == [(0, "note_on"), (120, "note_off"), (120, "note_on"), (480, "note_off")]
        assert out.active_dr == set()

    def test_flam_is_clamped_to_the_slot(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36, flam=10.0)], beats=0.5, when_beats=0.0)
        assert [t for t, _, _ in drum_ons(out)] == [0, out.ticks(0.5)]

    def test_choke_closes_an_open_hat_shortly_after_it_sounds(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=46)], beats=1.0, when_beats=0.0,
                        choke_openhat=True, choke_after_beats=0.25)
        chokes = [t for t, m in absolute(out.tr_dr)
                  if m.type == "note_on" and m.note == 42 and m.velocity == 1]
        assert chokes == [out.ticks(0.25)]
        assert out.active_dr == set() and out.dr_position == out.ticks(1.0)

    def test_no_choke_without_an_open_hat(self):
        out = MidiOut(bpm=120)
        out.drums_block([PercHit(note=36)], beats=1.0, when_beats=0.0,
                        choke_openhat=True, choke_after_beats=0.25)
        assert not [m for m in out.tr_dr if m.type == "note_on" and m.note == 42]


# --- finishing and writing ------------------------------------------------------

class TestOutput:
    def test_flush_to_end_releases_held_notes_and_closes_every_track(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.active_ch["soprano"].add(72)
        out.active_dr.add(36)
        out.flush_to_end(4.0)
        assert msgs(out.chord_tracks["soprano"], "note_off", note=72)
        assert msgs(out.tr_dr, "note_off", note=36)
        assert out.active_ch["soprano"] == set() and out.active_dr == set()
        for track in list(out.chord_tracks.values()) + [out.tr_dr]:
            assert [m.type for m in track[-1:]] == ["end_of_track"]
            assert msgs(track, "control_change", control=123)  # all notes off
        assert out.voice_positions["soprano"] == out.ticks(4.0) and out.dr_position == out.ticks(4.0)

    def test_to_bytes_is_a_type_1_midi_file(self):
        out = MidiOut(bpm=120, split_stems=True)
        out.play_voice_note("soprano", 72, 0.0, 1.0)
        data = out.to_bytes()
        parsed = mido.MidiFile(file=io.BytesIO(data))
        assert data[:4] == b"MThd"
        assert parsed.type == 1 and len(parsed.tracks) == 6

    def test_save_needs_a_path(self, tmp_path):
        with pytest.raises(ValueError):
            MidiOut(bpm=120).save()
        MidiOut(bpm=120, fname=str(tmp_path / "a.mid")).save()
        MidiOut(bpm=120).save(str(tmp_path / "b.mid"))
        assert (tmp_path / "a.mid").stat().st_size > 0
        assert (tmp_path / "b.mid").stat().st_size > 0


class TestStems:
    def _render(self, tmp_path, **kw):
        out = MidiOut(bpm=120, split_stems=True, **kw)
        out.play_voice_note("soprano", 72, 0.0, 1.0)
        out.play_voice_note("bass", 48, 0.0, 1.0)
        if kw.get("with_lead"):
            out.play_voice_note("lead", 76, 0.0, 1.0)
        out.drums_block([PercHit(note=36)], beats=1.0, when_beats=0.0)
        out.flush_to_end(1.0)
        base = str(tmp_path / "song.mid")
        out.save(base)
        return out.write_stems(base)

    def test_one_file_per_voice_and_the_drums(self, tmp_path):
        paths = self._render(tmp_path)
        assert sorted(p.rsplit("_", 1)[-1] for p in paths) == \
            ["alto.mid", "bass.mid", "drums.mid", "soprano.mid", "tenor.mid"]
        for path in paths:
            assert len(mido.MidiFile(path).tracks) == 2  # tempo map + the voice

    def test_a_stem_holds_only_its_own_notes(self, tmp_path):
        soprano = next(p for p in self._render(tmp_path) if p.endswith("_soprano.mid"))
        notes = {m.note for tr in mido.MidiFile(soprano).tracks for m in note_ons(tr)}
        assert notes == {72}

    def test_the_lead_gets_a_stem_too(self, tmp_path):
        paths = self._render(tmp_path, with_lead=True)
        assert len(paths) == 6 and any(p.endswith("_lead.mid") for p in paths)

    def test_no_stems_from_a_merged_render(self, tmp_path):
        out = MidiOut(bpm=120, split_stems=False)
        base = str(tmp_path / "song.mid")
        out.save(base)
        assert out.write_stems(base) == []
