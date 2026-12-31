"""Form as a rule: a song's form set going by ``times``, ``choose``, ``shuffle`` and
``walk`` (musicgen/form.py), checked in the song's way (musicgen/song_schema.py) and
drawn per take in build_spec."""
import json
import random
from pathlib import Path

import pytest

from musicgen import arrangement as A
from musicgen.errors import InvalidSongError
from musicgen.song_schema import check_song
from musicgen.web.generator_api import generate

ROOT = Path(__file__).resolve().parent.parent
BLOCKS = {name: {"keys": keys} for name, keys in
          (("a", "C::maj7"), ("b", "D::min7"), ("c", "E::min7"), ("d", "F::maj7"), ("e", "G::7"))}


def names(form, seed=1, **song):
    spec = A.build_spec({"blocks": BLOCKS, "form": form, **song}, rng=random.Random(seed))
    return [s["name"] for s in spec.sections]


def blocks_of(form, seed=1, **song):
    return [n.split("-")[0] for n in names(form, seed, **song)]


# --- what doesn't draw plays as it did -------------------------------------------

def _every_song_and_demo():
    for path in sorted((ROOT / "songs").glob("*.yml")):
        yield path.stem, A.parse_song(path.read_text())
    for demo in json.loads((ROOT / "library/demos.json").read_text())["demos"]:
        if "song" in demo:
            yield demo["song"], A.parse_song((ROOT / "songs" / f"{demo['song']}.yml").read_text())


@pytest.mark.parametrize("name, song", list(_every_song_and_demo()))
def test_a_song_whose_form_draws_nothing_leaves_the_takes_random_source_alone(name, song):
    rng = random.Random(5)
    before = rng.getstate()
    A.build_spec(song, rng=rng)
    assert rng.getstate() == before
    if song.get("form"):  # and plays the sections it is written out as
        assert A.build_spec(song).sections == A.build_spec(A.form_as_sections(song)).sections


def test_a_fixed_number_of_times_plays_the_block_that_often_in_a_row():
    assert names(["a", {"b": {"times": 3}}, "a"]) == ["a", "b", "b-2", "b-3", "a-2"]
    assert A.build_spec({"blocks": BLOCKS, "form": [{"b": {"times": 2, "tempo": 90}}]}).sections[1]["tempo"] == 90


# --- drawn: the same seed, the same form; a new take, a new one -------------------

def test_times_as_a_range_is_drawn_each_take_from_the_seed():
    counts = {len(names([{"a": {"times": "2:6"}}], seed)) for seed in range(40)}
    assert counts == {2, 3, 4, 5, 6}
    assert names([{"a": {"times": "2:6"}}], 7) == names([{"a": {"times": "2:6"}}], 7)


def test_choose_draws_one_and_weights_lean_it():
    picks = [blocks_of([{"choose": ["a", "b", "c"]}], seed)[0] for seed in range(60)]
    assert set(picks) == {"a", "b", "c"}
    leaning = [blocks_of([{"choose": {"a": 9, "b": 1}}], seed)[0] for seed in range(200)]
    assert leaning.count("a") > 150
    assert blocks_of([{"choose": {"a": 1, "b": 0}}], 3) == ["a"]


def test_shuffle_plays_each_once_in_an_order_drawn():
    orders = {tuple(blocks_of([{"shuffle": ["a", "b", "c", "d"]}], seed)) for seed in range(30)}
    assert all(sorted(order) == ["a", "b", "c", "d"] for order in orders)
    assert len(orders) > 5


def test_rules_nest():
    form = ["a", {"shuffle": [{"choose": [{"b": {"times": "1:3"}}, "c"]}, "d"]}, "e"]
    for seed in range(20):
        played = blocks_of(form, seed)
        assert played[0] == "a" and played[-1] == "e" and "d" in played
        middle = [b for b in played[1:-1] if b != "d"]
        assert middle in (["c"], ["b"], ["b", "b"], ["b", "b", "b"])


def test_a_walk_moves_only_where_it_may_and_ends_where_it_says():
    walk = {"from": "a", "moves": {"a": ["b", "c"], "b": ["a"], "c": {"a": 1, "d": 1}, "d": ["a"]}}
    allowed = {"a": {"b", "c"}, "b": {"a"}, "c": {"a", "d"}, "d": {"a"}}
    for seed in range(20):
        played = blocks_of([{"walk": {**walk, "steps": 12}}], seed)
        assert len(played) == 12 and played[0] == "a"
        assert all(nxt in allowed[here] for here, nxt in zip(played, played[1:]))
    # until a number of seconds: each block is one whole-note chord, 4 seconds at 60 bpm
    spec = A.build_spec({"blocks": BLOCKS, "defaults": {"chord_length": "w"}, "tempo": 60,
                         "form": [{"walk": {**walk, "until": {"seconds": 30}}}]}, rng=random.Random(2))
    assert len(spec.sections) == 8  # 4 seconds a block: the eighth reaches 32 s, whole


def test_the_same_seed_gives_the_same_form_and_another_seed_another():
    form = [{"walk": {"from": "a", "moves": {b: list(BLOCKS) for b in BLOCKS}, "steps": 10}}]
    assert names(form, 11) == names(form, 11)
    assert len({tuple(names(form, seed)) for seed in range(10)}) > 1


def test_drawing_the_form_takes_nothing_from_the_takes_random_source():
    rng = random.Random(3)
    before = rng.getstate()
    A.build_spec({"blocks": BLOCKS, "form": [{"shuffle": list(BLOCKS)}]}, rng=rng)
    assert rng.getstate() == before


def test_a_looped_song_draws_its_form_again_each_pass():
    song = {"blocks": BLOCKS, "defaults": {"chord_length": "w"}, "tempo": 60,
            "form": [{"shuffle": list(BLOCKS)}], "length": {"seconds": 200}}
    sections = A.build_spec(song, rng=random.Random(4)).sections
    passes = [tuple(s["name"].split("-")[0] for s in sections[i:i + 5]) for i in range(0, 50, 5)]
    assert all(sorted(p) == sorted(BLOCKS) for p in passes)
    assert len(set(passes)) > 3


def test_the_racks_changes_keep_a_drawn_form_and_its_draws():
    song = {"blocks": BLOCKS, "form": [{"shuffle": list(BLOCKS)}],
            "length": {"seconds": 60}}
    kept = A.with_overrides(song, {"tempo": 90})
    assert kept["form"] == song["form"] and "sections" not in kept
    plain = A.build_spec(song, rng=random.Random(8))
    faster = A.build_spec(song, rng=random.Random(8), overrides={"tempo": 90})
    first = len(BLOCKS)
    assert [s["name"] for s in faster.sections[:first]] == [s["name"] for s in plain.sections[:first]]
    assert all(s["tempo"] == 90 for s in faster.sections)


def test_a_take_with_a_rule_is_the_same_take_for_the_same_seed():
    text = "blocks: {a: {keys: 'C::maj7'}, b: {keys: 'D::min7'}, c: {keys: 'G::7'}}\n" \
           "form: [{shuffle: [a, b, c]}, {walk: {from: a, moves: {a: [b, c], b: [a], c: [a]}, steps: 6}}]\n"
    takes = {seed: generate({"song_yaml": text, "seed": seed}).midi for seed in (1, 1, 2, 3, 4)}
    assert generate({"song_yaml": text, "seed": 1}).midi == takes[1]
    assert len(set(takes.values())) > 1


# --- written wrong: said as the song format says things --------------------------

def check(form, blocks=BLOCKS):
    return check_song({"blocks": blocks, "form": form})


def problems(form, blocks=BLOCKS):
    with pytest.raises(InvalidSongError) as caught:
        check(form, blocks)
    return str(caught.value)


def test_an_unknown_block_says_the_nearest():
    said = problems(["a", "zz"])
    assert "Form entry 2 names the block 'zz'" in said and "Did you mean" not in said
    said = problems([{"shuffle": ["a", "chorsu"]}], {"a": {"keys": "C"}, "chorus": {"keys": "D"}})
    assert "'chorsu'" in said and "Did you mean 'chorus'?" in said
    said = problems([{"choose": {"a": 1, "chrous": 2}}], {"a": {"keys": "C"}, "chorus": {"keys": "D"}})
    assert "Did you mean 'chorus'?" in said


def test_times_past_its_limits_or_backwards_moves_with_a_warning():
    song, warnings = check([{"a": {"times": "6:2"}}])
    assert song["form"][0]["a"]["times"] == "2:6" and "backwards" in warnings[0]
    song, warnings = check([{"a": {"times": 0}}])
    assert song["form"][0]["a"]["times"] == 1 and "below the minimum" in warnings[0]
    song, warnings = check([{"a": {"times": 2.6}}])
    assert song["form"][0]["a"]["times"] == 3 and warnings
    assert "should be a number of times" in problems([{"a": {"times": "often"}}])


def test_an_unquoted_range_is_a_range():
    raw = A.parse_song("blocks: {a: {keys: C}}\nform: [{a: {times: 2:6}}]\n")
    assert raw["form"][0]["a"]["times"] == "2:6"
    assert check_song(raw)[0]["form"][0]["a"]["times"] == "2:6"


def test_a_walk_needs_an_end_moves_to_blocks_there_are_and_a_way_on():
    moves = {"a": ["b"], "b": ["a"]}
    assert "needs one end" in problems([{"walk": {"from": "a", "moves": moves}}])
    assert "needs one end" in problems([{"walk": {"from": "a", "moves": moves, "steps": 3,
                                                   "until": {"seconds": 9}}}])
    said = problems([{"walk": {"from": "a", "moves": {"a": ["bb"], "b": ["a"]}, "steps": 3}}])
    assert "'bb'" in said and "Did you mean 'b'?" in said
    assert "no moves from it" in problems([{"walk": {"from": "a", "moves": {"a": ["c"]}, "steps": 3}}])
    assert "isn't part of a walk" in problems([{"walk": {"from": "a", "moves": moves, "step": 3}}])


def test_a_rule_written_wrong_says_how_it_is_written():
    assert "takes a list of entries" in problems([{"shuffle": "a"}])
    assert "every weight is 0" in problems([{"choose": {"a": 0, "b": 0}}])
    assert "a rule of the form" in problems(["a"], {"a": {"keys": "C"}, "walk": {"keys": "D"}})
    assert "one of choose, shuffle, walk" in problems([{"a": {}, "b": {}}])


# --- in a layer's steps ------------------------------------------------------------

CELLS = {"c1": {"beats": 2, "melody": "q1 q2"}, "c2": {"beats": 2, "melody": "q3 q5"},
         "c3": {"beats": 3, "melody": "q5 q3 q1"}}


def layer_steps(steps, seed=1, cells=CELLS, layers=("one",), **layer):
    song = {"tempo": 120, "layers": [{"name": name, "instrument": "marimba", "cells": cells,
                                      "steps": steps, **layer} for name in layers]}
    spec = A.build_spec(song, rng=random.Random(seed))
    return [[step.get("melody") for step in played["steps"]] for played in spec.layers]


def test_a_layer_plays_its_cells_by_name_each_a_drawn_number_of_times():
    one, = layer_steps([{"c1": {"times": "2:4"}}, {"c2": {"times": "2:4"}}, "c3"])
    assert 2 <= one.count("q1 q2") <= 4 and 2 <= one.count("q3 q5") <= 4
    assert one[-1] == "q5 q3 q1" and one == sorted(one, key=["q1 q2", "q3 q5", "q5 q3 q1"].index)
    assert layer_steps([{"c1": {"times": "2:4"}}], seed=5) == layer_steps([{"c1": {"times": "2:4"}}], seed=5)


def test_layers_on_the_same_cells_draw_each_its_own_way_as_in_in_c():
    steps = [{cell: {"times": "2:8"}} for cell in CELLS]
    takes = layer_steps(steps, layers=("one", "two", "three", "four"))
    assert len({len(take) for take in takes}) > 1  # they part company
    assert all(take[0] == "q1 q2" and take[-1] == "q5 q3 q1" for take in takes)


def test_steps_written_in_place_take_times_and_the_rules():
    one, = layer_steps([{"beats": 2, "melody": "q1 q2", "times": 3},
                        {"shuffle": [{"beats": 1, "melody": "q3"}, {"beats": 1, "melody": "q4"}]},
                        {"choose": ["c1", "c2"]}], cells=CELLS)
    assert one[:3] == ["q1 q2"] * 3 and sorted(one[3:5]) == ["q3", "q4"] and one[5] in ("q1 q2", "q3 q5")


def test_a_layer_walks_from_cell_to_cell():
    one, = layer_steps([{"walk": {"from": "c1", "moves": {"c1": ["c2", "c3"], "c2": ["c1"],
                                                          "c3": ["c1"]}, "steps": 9}}])
    assert len(one) == 9 and one[0] == "q1 q2"
    assert all(a == "q1 q2" or b == "q1 q2" for a, b in zip(one, one[1:]))


def test_a_layers_draws_change_nothing_else_a_seed_plays():
    sections = [{"name": "a", "keys": "C::maj7", "beats": 16, "satb": "counterpoint"}]
    def notes(steps):
        song = {"sections": sections, "layers": [{"name": "x", "instrument": "marimba",
                                                  "cells": CELLS, "steps": steps}]}
        events, _ = A.build_events(A.build_spec(song, rng=random.Random(4)), rng=random.Random(4))
        return [e for e in events if getattr(e, "voice", None) in ("soprano", "alto", "tenor", "bass")]
    assert notes([{"shuffle": ["c1", "c2", "c3"]}]) == notes(["c1", "c2", "c3"])


def test_a_layer_step_with_a_process_lasts_one_run_of_it():
    song = {"tempo": 120, "layers": [
        {"name": "x", "instrument": "marimba", "steps": [
            {"melody": "e1 e2 e3", "process": {"on": "melody", "kind": "add"}}]},
        {"name": "y", "steps": [{"perc": {"main": "eb,er,ew"}, "process": {"on": "drums", "kind": "rotate"}}]}]}
    spec = A.build_spec(song, rng=random.Random(1))
    assert [layer["steps"][0]["beats"] for layer in spec.layers] == [3.0, 4.5]  # 0.5+1+1.5; 3 x 1.5
    events, beats = A.build_events(spec, rng=random.Random(1))
    tune = [e.pitch for e in events if getattr(e, "voice", None) == "x" and hasattr(e, "pitch")]
    assert tune == [60, 60, 62, 60, 62, 64]  # 1; 1 2; 1 2 3


@pytest.mark.parametrize("layer, says", [
    ({"cells": CELLS, "steps": ["c4"]}, "names the cell 'c4', which isn't one of c1, c2, c3"),
    ({"steps": ["c1"]}, "names the cell 'c1': there are no cells"),
    ({"cells": {"c1": {"beats": 2, "melody": "q1", "times": 2}}, "steps": ["c1"]},
     "times goes where the cell is played"),
    ({"cells": {"melody": {"beats": 2}}, "steps": ["melody"]}, "give the cell another name"),
    ({"steps": [{"melody": "q1"}]}, "needs beats"),
    ({"steps": [{"beats": 2, "melody": "q1", "process": {"on": "keys", "kind": "add"}}]},
     "a layer has no chords of its own"),
    ({"steps": [{"beats": 2, "process": {"on": "melody", "kind": "add"}}]},
     "Layer 'x', step 1: its process is on the melody, and it has none"),
    ({"cells": CELLS, "steps": [{"walk": {"from": "c1", "moves": {"c1": ["c2"]}, "steps": 3}}]},
     "The walk can reach 'c2' but has no moves from it"),
])
def test_a_layers_rules_written_wrong_say_why(layer, says):
    with pytest.raises(InvalidSongError, match=says):
        A.build_spec({"layers": [{"name": "x", "instrument": "marimba", **layer}]})
