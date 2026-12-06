"""The drum map (musicgen.percussion.drum_map): letter → GM drum note, loaded from a
percussion library file with a built-in fallback, and the process-wide
active map."""

import json

import pytest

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


def test_no_file_means_a_copy_of_the_fallback():
    mapping = load_drum_map_from(None)
    assert mapping == FALLBACK_DRUM_MAP and mapping is not FALLBACK_DRUM_MAP


@pytest.mark.parametrize("content", [None, "{not json", json.dumps({"drum_map": "nope"})])
def test_a_missing_or_unusable_file_falls_back(tmp_path, content):
    path = tmp_path / "lib.json"
    if content is not None:
        path.write_text(content)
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
