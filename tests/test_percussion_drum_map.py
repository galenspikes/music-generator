"""The drum map (musicgen.percussion.drum_map): letter → GM drum note, loaded from a
percussion library file with a built-in fallback, and the process-wide
active map."""

import json

import pytest

from musicgen.errors import SpecError
from musicgen.percussion import drum_map
from musicgen.percussion.drum_map import (
    DEFAULT_PERC_LIB, FALLBACK_DRUM_MAP, get_drum_map, load_drum_map_from, set_active_drum_map)


@pytest.fixture
def restore_active_map():
    yield
    set_active_drum_map(None)


def test_the_bundled_library_maps_single_letters_to_midi_notes():
    mapping = load_drum_map_from(DEFAULT_PERC_LIB)
    assert (mapping["b"], mapping["c"], mapping["g"]) == (36, 38, 42)  # kick, snare, hat
    assert all(len(k) == 1 and 0 <= v <= 127 for k, v in mapping.items())


def test_no_file_means_the_bundled_library():
    assert load_drum_map_from(None) == load_drum_map_from(DEFAULT_PERC_LIB)


def test_without_the_bundled_library_the_standard_letters_still_work(monkeypatch, tmp_path):
    monkeypatch.setattr(drum_map, "DEFAULT_PERC_LIB", tmp_path / "gone.json")
    mapping = load_drum_map_from(None)
    assert mapping == FALLBACK_DRUM_MAP and mapping is not FALLBACK_DRUM_MAP


@pytest.mark.parametrize("content, message", [
    (None, "Can't read the percussion library .*lib.json: No such file"),
    ("{not json", "lib.json isn't valid JSON"),
    ("[]", "lib.json should hold a 'drum_map' and 'groups'"),
])
def test_a_library_asked_for_by_name_has_to_be_one(tmp_path, content, message):
    path = tmp_path / "lib.json"
    if content is not None:
        path.write_text(content)
    with pytest.raises(SpecError, match=message):
        load_drum_map_from(path)


def test_a_library_can_leave_the_letters_alone(tmp_path):
    path = tmp_path / "lib.json"
    path.write_text(json.dumps({"groups": {}}))
    assert load_drum_map_from(path) == FALLBACK_DRUM_MAP


def test_a_library_overrides_and_extends_the_fallback(tmp_path):
    path = tmp_path / "lib.json"
    path.write_text(json.dumps({"drum_map": {
        "B": {"note": 35, "label": "Acoustic Bass Drum"},  # keys are lowercased
        "!": 60,                                           # a bare note number
        " ": 61, "?": "not a note", "&": {"label": "no note"},  # skipped
    }}))
    mapping = load_drum_map_from(path)
    assert (mapping["b"], mapping["!"]) == (35, 60)
    assert not {" ", "", "?", "&"} & set(mapping)
    assert mapping["c"] == FALLBACK_DRUM_MAP["c"]


def test_the_active_map_is_the_bundled_library_by_default(restore_active_map):
    drum_map._DRUM_MAP_CACHE = None
    assert get_drum_map() == load_drum_map_from(DEFAULT_PERC_LIB)


def test_set_active_drum_map_changes_what_get_drum_map_returns(tmp_path, restore_active_map):
    path = tmp_path / "lib.json"
    path.write_text(json.dumps({"drum_map": {"b": 99}}))
    assert set_active_drum_map(path)["b"] == 99
    assert get_drum_map()["b"] == 99


# A library groove plays the drums its name says. They were once written as if `k` were
# the kick, `s` the snare and `h` the hi-hat, which the map plays as ride, low tom and
# pedal hi-hat.
KICK, SNARE, CLOSED_HAT, OPEN_HAT, SIDE_STICK, CLAP, COWBELL = 36, 38, 42, 46, 37, 39, 56


def _drums(*patterns: str) -> set[int]:
    from musicgen.percussion.tokens import parse_pattern
    mapping = load_drum_map_from(DEFAULT_PERC_LIB)
    return {hit.note for p in patterns for _beats, hits in parse_pattern(p, mapping) for hit in hits}


def _groups() -> dict:
    return json.loads(DEFAULT_PERC_LIB.read_text())["groups"]


@pytest.mark.parametrize("name", ["rock:4/4:med", "rock:4/4:fast", "rock:4/4:halftime",
                                  "funk:4/4:med", "metal:4/4:blast-lite"])
def test_a_backbeat_groove_plays_kick_snare_and_hi_hat(name):
    assert {KICK, SNARE, CLOSED_HAT} <= _drums(*_groups()[name]["main"])


@pytest.mark.parametrize("name, drum", [("accents:4/4:openhat", OPEN_HAT),
                                        ("accents:4/4:cowbell", COWBELL),
                                        ("accents:4/4:clap", CLAP)])
def test_an_accent_plays_the_drum_it_is_named_for(name, drum):
    assert _drums(*_groups()[name]["interrupters"]) == {drum}


def test_the_tom_and_rim_fill_plays_a_tom_and_the_rim():
    assert _drums(*_groups()["fills:4/4:tomrim"]["interrupters"]) == {SIDE_STICK, 47}


def test_the_new_groove_fill_plays_the_beat_s_own_drums():
    from musicgen.ground import new_groove
    groove = new_groove()
    assert _drums(*groove["perc_interrupters"]) <= _drums(groove["perc_main"])
