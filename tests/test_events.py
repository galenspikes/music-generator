"""events: the typed event stream every render path builds, and its renderer.

Silence is stated: the drum lane is tiled end to end by hits and rests, and a
written rest is a Rest of its own. Swing is covered in test_swing_pan.
"""

import dataclasses
from types import SimpleNamespace

import pytest

from musicgen import arrangement as A
from musicgen import flat_render
from musicgen.events import (
    CHORDS, DRUMS, BlockChord, Control, DenseChord, DrumHits, Note, Program, Rest, Tempo,
    drum_events, lane_rests, render_events, sort_events)
from musicgen.midiout import MidiOut
from musicgen.percussion.tokens import PercHit
from musicgen.web import generator_api as api

KICK = PercHit(note=36)


def _tiles(events, start, end):
    """The events, in time order, cover start..end with no gap or overlap."""
    cursor = start
    for e in sorted(events, key=lambda e: e.when):
        assert e.when == pytest.approx(cursor), f"gap or overlap at {cursor}: {e}"
        cursor = e.when + e.dur
    assert cursor == pytest.approx(end)


def _drum_lane(events):
    return [e for e in events
            if isinstance(e, DrumHits) or (isinstance(e, Rest) and e.lane == DRUMS)]


# --- the types ------------------------------------------------------------------

def test_events_are_frozen_values():
    note = Note(0.0, 1.0, "soprano", 60)
    assert note == Note(0.0, 1.0, "soprano", 60)
    with pytest.raises(dataclasses.FrozenInstanceError):
        note.pitch = 61


def test_sort_orders_a_beat_tempo_first_and_each_rest_with_its_lane():
    at_zero = [DrumHits(0.0, 1.0, (KICK,)), Rest(0.0, 1.0, CHORDS), Note(0.0, 1.0, "alto", 64),
               Program(0.0, "alto", 4), Tempo(0.0, 90), Rest(0.0, 1.0, DRUMS),
               BlockChord(0.0, 1.0, (72, 67, 64, 48)), Control(0.0, "bass", 91, 40)]
    kinds = [(type(e).__name__, getattr(e, "lane", "")) for e in sort_events(at_zero)]
    assert kinds == [("Tempo", ""), ("Program", ""), ("Control", ""), ("Note", ""),
                     ("Rest", CHORDS), ("BlockChord", ""), ("DrumHits", ""), ("Rest", DRUMS)]


def test_sort_is_stable_within_a_kind():
    crash = DrumHits(4.0, 0.0, (PercHit(note=49),))
    downbeat = Rest(4.0, 4.0, DRUMS)
    assert sort_events([crash, downbeat]) == [crash, downbeat]


# --- stating the silences ---------------------------------------------------------

def test_lane_rests_fill_every_gap_and_the_tail():
    rests = lane_rests([(1.0, 1.0), (2.0, 0.5), (3.0, 1.0)], CHORDS, 0.0, 5.0)
    assert [(r.when, r.dur) for r in rests] == [(0.0, 1.0), (2.5, 0.5), (4.0, 1.0)]
    assert {r.lane for r in rests} == {CHORDS}


def test_lane_rests_of_nothing_is_one_rest():
    assert lane_rests([], DRUMS, 2.0, 6.0) == [Rest(2.0, 4.0, DRUMS)]


def test_drum_events_keep_each_rest_token_and_tile_the_span():
    tl = [(0.0, 0.5, [KICK]), (0.5, 0.5, []), (1.0, 0.5, []), (1.5, 0.5, [KICK])]
    events = drum_events(tl, 8.0, 12.0)
    assert [type(e).__name__ for e in events] == ["DrumHits", "Rest", "Rest", "DrumHits", "Rest"]
    assert events[-1] == Rest(10.0, 2.0, DRUMS)    # the groove stopped early
    _tiles(events, 8.0, 12.0)


def test_no_groove_is_one_drum_rest():
    assert drum_events([], 0.0, 16.0) == [Rest(0.0, 16.0, DRUMS)]


# --- rendering --------------------------------------------------------------------

def test_a_drum_rest_moves_the_drum_track_and_a_chord_rest_writes_nothing():
    midi = MidiOut(120)
    render_events(midi, [Rest(0.0, 1.5, DRUMS), Rest(0.0, 2.0, CHORDS),
                         DenseChord(2.0, 1.0, ())])
    assert midi.dr_position == 1.5
    assert not any(m.type == "note_on" for tr in midi.mid.tracks for m in tr)


def test_rendering_something_else_is_an_error():
    with pytest.raises(TypeError):
        render_events(MidiOut(120), [SimpleNamespace(when=0.0)])


# --- every render path tiles the drum lane --------------------------------------

def _flat_events(monkeypatch, spec):
    captured = []
    real = flat_render.render_events
    monkeypatch.setattr(flat_render, "render_events",
                        lambda midi, events, **kw: (captured.extend(events),
                                                    real(midi, events, **kw)))
    api.generate(spec)
    return captured


def test_the_home_drum_lane_is_one_rest(monkeypatch):
    events = _flat_events(monkeypatch, {"seconds": 8})   # 16 beats at 120 bpm
    assert _drum_lane(events) == [Rest(0.0, 16.0, DRUMS)]


def test_a_flat_groove_tiles_the_drum_lane(monkeypatch):
    events = _flat_events(monkeypatch, {"seconds": 8, "perc_main": "ek,er,ec,er",
                                        "perc_interrupters": ["qk,qr"],
                                        "perc_fill_rate": 0.5})
    lane = _drum_lane(events)
    assert any(isinstance(e, Rest) for e in lane) and any(isinstance(e, DrumHits) for e in lane)
    _tiles(lane, 0.0, 16.0)


def test_a_song_drum_lane_rests_through_a_section_without_drums():
    spec = A.build_spec({
        "title": "t", "tempo": 120, "defaults": {"chord_length": "q"},
        "sections": [
            {"name": "in", "bars": 1, "keys": "C::maj"},
            {"name": "groove", "bars": 1, "keys": "G::maj", "perc": {"main": "qk,qr,qk,qr"},
             "transition": {"crash": True}},
            {"name": "out", "bars": 1, "keys": "C::maj"},
        ],
    })
    events, total = A.build_events(spec)
    lane = _drum_lane(events)
    assert lane[0] == Rest(0.0, 4.0, DRUMS)          # the intro has no groove
    assert lane[-1] == Rest(8.0, 4.0, DRUMS)         # nor the outro...
    assert lane[-2].when == 8.0 and lane[-2].dur == 0.0  # ...after the crash into it
    _tiles(lane, 0.0, total)


def test_a_chart_that_ends_on_a_written_rest_ends_silent(monkeypatch):
    # every beat is "chord, rest" — so the piece ends on a rest: no chord is
    # re-struck over it, and the drums are not cut short where the chords stop
    events = _flat_events(monkeypatch, {"seconds": 2, "chord_interrupters": ["ec,er"],
                                        "chord_fill_rate": 1.0, "perc_main": "eb"})
    chord_lane = sorted((e for e in events if isinstance(e, BlockChord)
                         or (isinstance(e, Rest) and e.lane == CHORDS)), key=lambda e: e.when)
    assert chord_lane[-1] == Rest(3.5, 0.5, CHORDS)
    _tiles(chord_lane, 0.0, 4.0)
    drums = _drum_lane(events)
    assert DrumHits(3.5, 0.125, drums[0].hits) in drums    # the kick under the last rest
    _tiles(drums, 0.0, 4.0)
