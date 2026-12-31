"""The sustain pedal (CC64): ``pedal`` off, held or change, on the voices' channels."""

import random
from io import BytesIO
from pathlib import Path

import mido
import pytest

from musicgen import arrangement as A
from musicgen.errors import SpecError
from musicgen.song_schema import check_song
from musicgen.web import generator_api
from musicgen.web.param_schema import parameter_schema

SONGS = sorted((Path(__file__).resolve().parents[1] / "songs").glob("*.yml"))
LEAD_CH, DRUM_CH = 4, 9


def _song(*sections, **defaults):
    return {"defaults": {"chord_length": "w", "tempo": 60, **defaults},
            "sections": [{"name": f"s{i}", "keys": "C::maj7, F::maj7", "beats": 8, **sec}
                         for i, sec in enumerate(sections)]}


def _midi(song) -> mido.MidiFile:
    raw = A.build_midi(A.build_spec(song), random.Random(1)).to_bytes()
    return mido.MidiFile(file=BytesIO(raw))


def _pedal(mid: mido.MidiFile) -> dict[int, list[tuple[float, int]]]:
    """Each channel's pedal messages, as (beat, value)."""
    out: dict[int, list] = {}
    for track in mid.tracks:
        now = 0
        for msg in track:
            now += msg.time
            if msg.type == "control_change" and msg.control == 64:
                out.setdefault(msg.channel, []).append((now / mid.ticks_per_beat, msg.value))
    return {ch: sorted(moves) for ch, moves in out.items()}


def _last_beat(mid: mido.MidiFile) -> float:
    return max(sum(msg.time for msg in track) for track in mid.tracks) / mid.ticks_per_beat


@pytest.mark.parametrize("path", SONGS, ids=lambda p: p.stem)
def test_no_song_sends_the_pedal_and_saying_off_changes_nothing(path):
    song = A.parse_song(path.read_text())
    off = {**song, "defaults": {**(song.get("defaults") or {}), "pedal": "off"}}
    as_it_was = A.build_midi(A.build_spec(song), random.Random(1)).to_bytes()
    assert _pedal(mido.MidiFile(file=BytesIO(as_it_was))) == {}
    assert A.build_midi(A.build_spec(off), random.Random(1)).to_bytes() == as_it_was


def test_held_is_down_for_the_section_and_up_two_seconds_after_the_last_note():
    mid = _midi(_song({"pedal": "held"}))
    pedal = _pedal(mid)
    assert sorted(pedal) == [0, 1, 2, 3]                 # the voices: not the lead or drums
    assert pedal[0] == [(0.0, 127), (10.0, 0)]           # 8 beats at 60 bpm, then 2 seconds
    assert _last_beat(mid) == 10.0                       # the take ends as the pedal comes up


def test_the_ring_at_the_end_is_two_seconds_at_the_closing_tempo():
    pedal = _pedal(_midi(_song({"pedal": "held", "tempo": "60:120"})))
    assert pedal[0][-1] == (12.0, 0)                     # 2 seconds at 120 bpm


def test_change_lifts_at_each_chord_and_presses_a_32nd_note_later():
    pedal = _pedal(_midi(_song({"pedal": "change"})))
    assert pedal[0] == [(0.125, 127), (4.0, 0), (4.125, 127), (10.0, 0)]


def test_change_presses_again_only_if_the_chord_lasts_past_a_32nd_note():
    song = _song({"pedal": "change", "beats": 1, "chord_length": "s", "chord_interrupters": ["sc,tc,tc"],
                  "chord_fill_rate": 1.0})
    mid = _midi(song)                                    # a 16th, then two 32nds, twice
    assert _pedal(mid)[0] == [(0.125, 127), (0.25, 0), (0.625, 127), (0.75, 0)]
    assert _last_beat(mid) == 1.0                        # nothing held to ring on at the end


def test_held_sections_one_after_another_keep_it_down_across_the_join():
    pedal = _pedal(_midi(_song({"pedal": "held"}, {"pedal": "held"})))
    assert pedal[0] == [(0.0, 127), (18.0, 0)]


def test_a_held_section_after_a_changing_one_is_lifted_and_pressed_at_the_join():
    pedal = _pedal(_midi(_song({"pedal": "change"}, {"pedal": "held"})))
    assert pedal[0][-3:] == [(8.0, 0), (8.0, 127), (18.0, 0)]


def test_a_section_without_it_after_one_with_it_is_lifted_at_the_join_and_the_end_is_not_moved():
    mid = _midi(_song({"pedal": "held"}, {}))
    assert _pedal(mid)[0] == [(0.0, 127), (8.0, 0)]
    assert _last_beat(mid) == 16.0


def test_a_groove_without_split_stems_holds_the_one_channel_the_chords_are_on():
    defaults = {p["name"]: p["default"] for p in parameter_schema()}
    take = generator_api.generate({**defaults, "seed": 1, "voicing": "dense", "pedal": "held",
                                   "seconds": 4})
    assert sorted(_pedal(mido.MidiFile(file=BytesIO(take.midi)))) == [0]


def test_a_melody_on_the_sopranos_channel_is_held_and_the_lead_is_not():
    song = _song({"pedal": "held", "melody": "q1 q3 q5 q3", "lead": {"density": 1.0}})
    pedal = _pedal(_midi(song))
    assert 0 in pedal and LEAD_CH not in pedal and DRUM_CH not in pedal


def test_a_value_that_isnt_a_pedal_names_the_nearest():
    with pytest.raises(SpecError, match="held"):
        check_song(_song({"pedal": "helf"}))
