"""Layers: parts on their own timeline beside a song's sections, each looping its
material at its own length, through every section change, from a random source of
its own (docs/reference/song-format.md, "Layers")."""

import copy
import random
from pathlib import Path

import mido
import pytest
import yaml

from musicgen import arrangement as A
from musicgen.errors import InvalidSongError
from musicgen.notes import DRUM_CH, LAYER_CHANNELS
from musicgen.percussion.drum_map import load_drum_map_from
from musicgen.settings import MAX_SECONDS

SONGS = sorted((Path(__file__).resolve().parents[1] / "songs").glob("*.yml"))
TPB = 480


def take(raw: dict, seed: int = 7, touch: str = "human", **options) -> mido.MidiFile:
    spec = A.build_spec(copy.deepcopy(raw), touch, touch, **options)
    midi = A.build_midi(spec, rng=random.Random(seed), drum_map=load_drum_map_from(None))
    return midi.mid


def notes(track) -> list[tuple[float, int, int, int]]:
    """(beat, channel, pitch, velocity) of each note a track strikes."""
    now, out = 0, []
    for msg in track:
        now += msg.time
        if msg.type == "note_on" and msg.velocity:
            out.append((now / TPB, msg.channel, msg.note, msg.velocity))
    return out


def by_part(mid: mido.MidiFile, names: list[str]) -> dict[str, list]:
    """Each track's notes, by the part it is: the conductor, the voices and the
    drums first, then ``names``, the layers, in the order the song gives them,
    melodic ones before drum ones."""
    return dict(zip(names, (notes(t) for t in mid.tracks)))


def song(*layers, sections=None, **top) -> dict:
    return {"title": "t", "tempo": 120,
            "sections": sections if sections is not None else [
                {"name": "a", "keys": "C::maj7", "beats": 8},
                {"name": "b", "keys": "G::maj7", "beats": 8, "key": "G"}],
            **({"layers": list(layers)} if layers else {}), **top}


BELLS = {"name": "bells", "instrument": "vibraphone",
         "steps": [{"beats": 3, "melody": "e5 e3 q1'"}, {"beats": 2},
                   {"beats": 40, "melody": "q1 q2 q3 h5 er"}]}
HAND_DRUM = {"name": "hand drum",
             "steps": [{"beats": 64, "perc": {"main": "eb,er,ew,er,ew,es,es",
                                                "interrupters": ["ew,ew,ew,ew,ew"],
                                                "fill_rate": 0.3}}]}


# --- nothing else changes -------------------------------------------------------------

@pytest.mark.parametrize("path", SONGS, ids=[p.stem for p in SONGS])
@pytest.mark.parametrize("touch", ["uniform", "human", "random"])
def test_a_layer_leaves_every_other_part_of_every_song_as_it_was(path, touch):
    raw = yaml.safe_load(path.read_text())
    before = take(raw, touch=touch)
    with_layers = take({**raw, "layers": [BELLS, HAND_DRUM]}, touch=touch)
    kept = len(before.tracks)
    assert [notes(t) for t in with_layers.tracks[:kept]] == [notes(t) for t in before.tracks]
    assert [list(t) for t in with_layers.tracks[:kept]] == [list(t) for t in before.tracks]
    assert notes(with_layers.tracks[kept]) and notes(with_layers.tracks[kept + 1])


def test_adding_removing_or_reordering_a_layer_changes_no_other_layer():
    other = {"name": "other", "steps": [{"beats": 32, "melody": "e1 e5 q3"}]}

    def bells(*layers):
        mid = take(song(*layers))
        track = next(t for t in mid.tracks if any(
            m.type == "program_change" and m.program == 11 for m in t))
        return [(beat, pitch, vel) for beat, _ch, pitch, vel in notes(track)]

    alone = bells(BELLS)
    assert alone == bells(other, BELLS) == bells(BELLS, other) == bells(BELLS, HAND_DRUM)


def test_a_layer_draws_the_same_for_the_same_seed_and_differs_by_seed():
    raw = song(HAND_DRUM)
    assert notes(take(raw, seed=1).tracks[-1]) == notes(take(raw, seed=1).tracks[-1])
    assert notes(take(raw, seed=1).tracks[-1]) != notes(take(raw, seed=2).tracks[-1])


# --- what a layer plays -----------------------------------------------------------------

def test_a_melody_loops_at_its_own_length_through_the_section_change():
    layer = {"name": "x", "steps": [{"beats": 16, "melody": "q1 q2 h3"}]}  # 4 beats
    played = notes(take(song(layer), touch="uniform").tracks[-1])
    assert [beat for beat, *_ in played] == [0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14]
    # degrees 1 2 3 in C, then in G from beat 8, where the section in G starts
    assert [pitch % 12 for _b, _c, pitch, _v in played] == [0, 2, 4] * 2 + [7, 9, 11] * 2


def test_a_tune_that_does_not_divide_the_section_carries_on_across_it():
    layer = {"name": "x", "steps": [{"beats": 16, "melody": "q1 q2 q3"}], "key": "C"}
    played = notes(take(song(layer), touch="uniform").tracks[-1])
    # 3 beats round, so beat 8 is the tune's third note: nothing starts again there
    assert [pitch % 12 for _b, _c, pitch, _v in played][7:10] == [2, 4, 0]


def test_a_steps_key_and_mode_win_over_the_section_under_it():
    layer = {"name": "x", "key": "Eb", "mode": "dorian",
             "steps": [{"beats": 8, "melody": "q1 q3"}, {"beats": 8, "melody": "q1 q3", "key": "A"}]}
    played = [p % 12 for _b, _c, p, _v in notes(take(song(layer), touch="uniform").tracks[-1])]
    assert played[:2] == [3, 6]                 # Eb, and dorian's minor third: Gb
    assert played[8:10] == [9, 0]               # A dorian


def test_a_chord_relative_melody_follows_the_chord_under_it():
    sections = [{"name": "a", "keys": "C::maj, F::maj", "chord_length": "w", "beats": 8}]
    layer = {"name": "x", "melody_relative": "chord", "steps": [{"beats": 8, "melody": "w1"}]}
    played = [p % 12 for _b, _c, p, _v in notes(take(song(layer, sections=sections)).tracks[-1])]
    assert played == [0, 5]


def test_a_silent_step_is_a_late_entry_and_a_layer_stops_where_the_song_ends():
    layer = {"name": "x", "steps": [{"beats": 5}, {"beats": 100, "melody": "q1"}]}
    played = notes(take(song(layer)).tracks[-1])
    assert played[0][0] == 5 and played[-1][0] == 15
    layer = {"name": "x", "steps": [{"beats": 2, "melody": "q1"}]}
    assert [b for b, *_ in notes(take(song(layer)).tracks[-1])] == [0, 1]  # then silence


def test_a_layer_starts_again_with_each_pass_of_a_song_with_a_length():
    layer = {"name": "x", "steps": [{"beats": 3, "melody": "q1"}]}
    raw = song(layer, length={"seconds": 16})       # two passes of 16 beats at 120
    assert [b for b, *_ in notes(take(raw).tracks[-1])] == [0, 1, 2, 16, 17, 18]


def test_layers_have_channels_of_their_own_and_their_own_mix():
    layers = [{"name": f"l{i}", "steps": [{"beats": 4, "melody": "q1"}]} for i in range(10)]
    layers[0] |= {"instrument": "cello", "mix": {"pan": 10, "reverb": 70}}
    mid = take(song(*layers))
    tracks = mid.tracks[-10:]
    assert [notes(t)[0][1] for t in tracks] == list(LAYER_CHANNELS)
    first = tracks[0]
    assert [m.program for m in first if m.type == "program_change"] == [42]
    assert {(m.control, m.value) for m in first if m.type == "control_change"} >= {(10, 10), (91, 70)}


def test_a_drum_layer_plays_on_the_drum_channel_on_a_track_of_its_own():
    raw = song(HAND_DRUM, sections=[{"name": "a", "keys": "C::maj7", "beats": 16,
                                      "perc": {"main": "qb,qc"}}])
    mid = take(raw)
    drums, layer = mid.tracks[-2], mid.tracks[-1]
    assert {ch for _b, ch, _p, _v in notes(layer)} == {DRUM_CH}
    assert notes(drums) == notes(take(song(sections=raw["sections"])).tracks[-1])
    assert not notes(take(raw, no_perc=True).tracks[-1])


def test_each_layer_is_named_in_the_take():
    from musicgen.web.results import ResultSerializer
    mid = take(song(BELLS, HAND_DRUM))
    names = [t.name for t in ResultSerializer().track_infos(mid)]
    assert names[-2:] == ["bells", "hand drum"]


def test_each_layer_is_its_own_stem(tmp_path):
    spec = A.build_spec(song(BELLS, HAND_DRUM))
    paths = A.render(spec, str(tmp_path / "s.mid"), stems=True, rng=random.Random(1))
    assert {Path(p).name for p in paths} >= {"s_bells.mid", "s_hand-drum.mid"}


# --- a song of only layers ---------------------------------------------------------------

def test_a_song_of_only_layers_lasts_as_long_as_its_longest():
    raw = {"tempo": 60, "defaults": {"key": "D"},
           "layers": [{"name": "a", "steps": [{"beats": 17, "melody": "q1 er"}]},
                      {"name": "b", "steps": [{"beats": 21, "melody": "h3"}]}]}
    spec = A.build_spec(raw)
    assert A.song_seconds(spec) == 21
    events, beats = A.build_events(spec, rng=random.Random(1))
    assert beats == 21
    mid = take(raw)
    first = notes(mid.tracks[-2])
    assert first[0][2] % 12 == 2                    # the song's key: D
    assert first[-1][0] == 16.5                     # 17 beats of a 1.5-beat tune


def test_a_song_of_only_layers_loops_to_its_length_and_stops_at_the_limit():
    raw = {"tempo": 120, "length": {"seconds": 10},
           "layers": [{"name": "a", "steps": [{"beats": 4, "melody": "q1"}]}]}
    assert A.song_seconds(A.build_spec(raw)) == 10
    assert [b for b, *_ in notes(take(raw).tracks[-1])] == list(range(20))  # 5 passes
    long = {"tempo": 60, "layers": [{"name": "a", "steps": [{"beats": 6000}]}]}
    spec = A.build_spec(long)
    assert A.song_seconds(spec) == MAX_SECONDS
    assert spec.warnings == [f"The song lasts 6000 seconds, above the maximum: "
                             f"it stops at {MAX_SECONDS:g}."]


# --- the song format -------------------------------------------------------------------

def problems(raw) -> str:
    with pytest.raises(InvalidSongError) as caught:
        A.build_spec(raw)
    return str(caught.value)


@pytest.mark.parametrize("layer, problem", [
    ({"name": "x", "steps": [{"beats": 4, "melodie": "q1"}]},
     "Layer 'x': steps #1: melodie isn't a setting. Did you mean 'melody'?"),
    ({"name": "x", "instrumnet": "cello", "steps": [{"beats": 4}]},
     "Layer 'x': instrumnet isn't a setting. Did you mean 'instrument'?"),
    ({"name": "x", "steps": [{"melody": "q1"}]}, "Layer 'x': steps #1 needs beats"),
    ({"name": "x", "steps": [{"beats": 4, "melody": "q1", "perc": {"main": "qb"}}]},
     "Layer 'x': steps #1 has a melody and perc"),
    ({"name": "x", "steps": [{"beats": 4, "melody": "q1"}, {"beats": 4, "perc": {"main": "qb"}}]},
     "Layer 'x' plays a melody and drums: make them two layers."),
    ({"name": "x"}, "Layer 'x' needs steps"),
    ({"name": "x", "steps": []}, "Layer 'x': steps should be a list of steps"),
    ({"steps": [{"beats": 4}]}, "Layer 1 needs a name."),
    ({"name": "bass", "steps": [{"beats": 4}]}, "every song has a part called 'bass'"),
    ({"name": "x", "steps": [{"beats": 4, "melody": "q9x"}]}, "Layer 'x': steps #1: melody:"),
])
def test_a_mistake_in_a_layer_says_where_it_is(layer, problem):
    assert problem in problems(song(layer))


def test_two_layers_cannot_share_a_name_and_ten_melodic_layers_is_the_most():
    assert "two layers are called 'x'" in problems(song(
        {"name": "x", "steps": [{"beats": 4}]}, {"name": "x", "steps": [{"beats": 4}]}))
    eleven = [{"name": f"l{i}", "steps": [{"beats": 4}]} for i in range(11)]
    assert "11 melodic layers: there are channels for 10" in problems(song(*eleven))
    drums = [{"name": f"d{i}", "steps": [{"beats": 4, "perc": {"main": "qb"}}]} for i in range(11)]
    A.build_spec(song(*drums))  # drum layers share the drum channel


def test_a_step_past_its_limits_moves_to_them_with_a_warning():
    spec = A.build_spec(song({"name": "x", "steps": [{"beats": 0.01, "melody": "t1"}]}))
    assert spec.warnings == ["Layer 'x': steps #1: beats: 0.01 is below the minimum, using 0.125."]


def test_a_drum_layer_says_its_instrument_and_mix_do_nothing():
    spec = A.build_spec(song({"name": "d", "instrument": "cello", "mix": {"vol": 3},
                              "steps": [{"beats": 4, "perc": {"main": "qb"}}]}))
    assert spec.warnings == [
        "Layer 'd': instrument does nothing: a drum layer plays on the drum channel, "
        "with the drums' instrument and mix.",
        "Layer 'd': mix does nothing: a drum layer plays on the drum channel, "
        "with the drums' instrument and mix."]
