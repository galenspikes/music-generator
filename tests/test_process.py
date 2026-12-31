"""Processes: a section's melody, chords or drums changed each time they come round
(musicgen/process.py), checked in the song's way and played by the lanes."""
import random
from pathlib import Path

import pytest

from musicgen import arrangement as A
from musicgen import process as P
from musicgen.errors import InvalidSongError
from musicgen.events import DrumHits, Note

ROOT = Path(__file__).resolve().parent.parent


def counts(kind, whole, **how):
    return [count for _offset, count in P.shapes(P.Process("melody", kind, **how), whole)]


# --- one run ---------------------------------------------------------------------

def test_add_grows_by_step_until_whole_and_back_takes_it_away_again():
    assert counts("add", 8, start=2) == [2, 3, 4, 5, 6, 7, 8]
    assert counts("add", 8, start=2, back=True) == [2, 3, 4, 5, 6, 7, 8, 7, 6, 5, 4, 3, 2]
    assert counts("add", 8, start=2, step=3) == [2, 5, 8]  # the last step makes it whole


def test_subtract_is_add_the_other_way_round():
    assert counts("subtract", 5) == [5, 4, 3, 2, 1]
    assert counts("subtract", 5, start=3, back=True) == [5, 4, 3, 4, 5]


def test_rotate_starts_later_each_pass_until_its_back_where_it_started():
    process = P.Process("melody", "rotate", step=2)
    assert P.shapes(process, 6) == [(0, 6), (2, 6), (4, 6)]
    assert P.figure("abcdef", (2, 6)) == list("cdefab")
    assert len(P.shapes(P.Process("melody", "rotate", step=1), 12)) == 12


def test_past_one_run_rotate_carries_on_and_the_others_hold_their_last_figure():
    rotate = P.figures(P.Process("melody", "rotate"), "abc")
    assert ["".join(next(rotate)) for _ in range(5)] == ["abc", "bca", "cab", "abc", "bca"]
    add = P.figures(P.Process("melody", "add", start=1), "abc")
    assert ["".join(next(add)) for _ in range(5)] == ["a", "ab", "abc", "abc", "abc"]


def test_a_pass_lasts_its_figure_times_round_or_its_beats():
    def beats_of(figure):
        return float(len(figure))
    twice = P.timeline(P.Process("melody", "add", times=2), "abc", beats_of)
    assert [(a, b) for a, b, _ in twice] == [(0, 2), (2, 6), (6, 12)]
    eight = P.timeline(P.Process("melody", "add", beats=8), "abc", beats_of, total=20)
    assert [(a, b, "".join(f)) for a, b, f in eight] == [(0, 8, "a"), (8, 16, "ab"), (16, 20, "abc")]


# --- in a song -------------------------------------------------------------------

def build(section, seed=1, **song):
    spec = A.build_spec({"sections": [{"name": "s", **section}], **song}, rng=random.Random(seed))
    events, beats = A.build_events(spec, rng=random.Random(seed))
    return spec, events, beats


def voice(events, name):
    return [(e.when, e.dur, e.pitch) for e in events if isinstance(e, Note) and e.voice == name]


ADDITIVE_IN_ONE = {
    "name": "additive",
    "keys": "A::min*4, F::maj/A*4, D::min/A*4, E::sus4/A*2, E::maj/A*2, D::min/A*2, "
            "F::maj/A*4, A::min*5",
    "melody": "e1 e2 e3 e4 e5 e6 e7 e1'",
    "process": {"on": "melody", "kind": "add", "from": 2, "back": True, "beats": 8},
}


def test_additive_melody_as_one_section_plays_the_melody_of_its_thirteen():
    """The song's 13 sections, one a step, and one section with an ``add`` process:
    the same tune, note for note, over the same chords at the same times. (The bass's
    arpeggio and the inner voices' spacing start again at each of the 13 sections'
    starts and run on through the one, so those differ where a section began.)"""
    song = A.parse_song((ROOT / "songs/additive-melody.yml").read_text())
    written, beats = A.build_events(A.build_spec(song, rng=random.Random(1)),
                                    rng=random.Random(1))
    one = {**song, "sections": [{**ADDITIVE_IN_ONE, "beats": 108}]}
    processed, one_beats = A.build_events(A.build_spec(one, rng=random.Random(1)),
                                          rng=random.Random(1))
    assert one_beats == beats == 108
    assert voice(processed, "soprano") == voice(written, "soprano")
    for part in ("alto", "tenor", "bass"):
        assert ([when for when, _d, _p in voice(processed, part)]
                == [when for when, _d, _p in voice(written, part)])


def test_a_section_with_a_process_and_no_length_lasts_one_run():
    spec, _events, beats = build({**ADDITIVE_IN_ONE})
    assert beats == 13 * 8
    _spec, events, beats = build({"keys": "C::maj7", "melody": "e1 e2 e3 e4",
                                  "process": {"on": "melody", "kind": "add", "times": 2}})
    assert beats == 2 * 0.5 * (1 + 2 + 3 + 4)
    assert [p for _w, _d, p in voice(events, "soprano")][:6] == [60, 60, 60, 62, 60, 62]


def test_a_written_length_wins_and_the_process_holds_its_last_figure():
    _spec, events, beats = build({"keys": "C::maj7", "melody": "e1 e2", "beats": 6,
                                  "process": {"on": "melody", "kind": "add", "times": 1}})
    assert beats == 6
    assert [w for w, _d, _p in voice(events, "soprano")] == [0, 0.5, 1, 1.5, 2, 2.5, 3,
                                                             3.5, 4, 4.5, 5, 5.5]
    assert [p for _w, _d, p in voice(events, "soprano")][:4] == [60, 60, 62, 60]


def test_rotate_on_drums_shifts_the_main_pattern_a_slot_each_pass():
    _spec, events, beats = build({"keys": "C::maj7", "perc": {"main": "eb,er,eq,er"},
                                  "process": {"on": "drums", "kind": "rotate"}})
    assert beats == 4 * 2  # four passes of two beats, back where it started
    kicks = [e.when for e in events if isinstance(e, DrumHits)
             and any(hit.note == 36 for hit in e.hits)]
    assert kicks == [0, 3.5, 5, 6.5]


def test_add_on_keys_writes_the_chart_out_pass_by_pass():
    spec, events, beats = build({"keys": "C::maj7, F::maj7, G::7", "chord_length": "w",
                                 "process": {"on": "keys", "kind": "add"}})
    assert beats == 4 * (1 + 2 + 3)
    roots = [p % 12 for _w, _d, p in voice(events, "bass")]
    assert roots == [0, 0, 5, 0, 5, 7]


def test_the_same_song_without_a_process_plays_as_before():
    plain = {"keys": "C::maj7", "melody": "e1 e2 e3"}
    assert build(plain)[1] == build({**plain, "process": None})[1]


# --- errors and warnings ---------------------------------------------------------

@pytest.mark.parametrize("section, says", [
    ({"process": {"on": "melody", "kind": "add"}}, "its process is on the melody, and it has none"),
    ({"process": {"on": "drums", "kind": "add"}}, "on the drums, and it has no main pattern"),
    ({"perc": {"main": "eb", "stages": ["4:eb"]}, "process": {"on": "drums", "kind": "add"}},
     "can't have stages as well"),
    ({"melody": "e1", "process": {"on": "melody", "kind": "rotate", "back": True}},
     "back is for add and subtract"),
    ({"melody": "e1", "process": {"on": "melody", "kind": "add", "times": 2, "beats": 4}},
     "not both"),
    ({"melody": "e1", "process": {"on": "melodie", "kind": "add"}}, "Did you mean 'melody'"),
    ({"melody": "e1", "process": {"kind": "add"}}, "needs on"),
    ({"melody": "e1", "process": {"on": "melody", "kind": "add", "stpe": 2}}, "Did you mean 'step'"),
])
def test_a_process_that_cant_play_says_why(section, says):
    with pytest.raises(InvalidSongError, match=says):
        build({"keys": "C::maj7", **section})


def test_a_process_under_defaults_isnt_a_setting():
    with pytest.raises(InvalidSongError, match="defaults.process isn't a setting"):
        build({"keys": "C::maj7"}, defaults={"process": {"on": "keys", "kind": "add"}})


def test_numbers_past_their_limits_move_with_a_warning():
    spec, _events, _beats = build({"keys": "C::maj7", "melody": "e1 e2 e3",
                                   "process": {"on": "melody", "kind": "add", "from": 5,
                                               "step": 0.6}})
    assert any("step: 0.6 is below the minimum, using 1" in w for w in spec.warnings)
    assert any("process from 5 is past the 3 notes in its melody, so it starts whole" in w
               for w in spec.warnings)


def test_no_drums_drops_a_drum_process_and_keeps_its_length():
    spec = A.build_spec({"sections": [{"name": "s", "keys": "C::maj7", "perc": {"main": "eb,eq"},
                                       "process": {"on": "drums", "kind": "rotate"}}]},
                        no_perc=True)
    assert A._beats(spec.sections[0]) == 2.0
    assert "process" not in spec.sections[0]


def test_on_in_a_song_file_is_the_word_not_true():
    """YAML 1.1 reads on, off, yes and no as true or false; a song reads them as YAML
    1.2 does, as words, so ``process: {on: melody}`` says what it looks like."""
    song = A.parse_song("process: {on: melody}\nback: true\nwords: [yes, no, off, False]\n")
    assert song == {"process": {"on": "melody"}, "back": True, "words": ["yes", "no", "off", False]}
