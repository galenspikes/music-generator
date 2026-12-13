"""params: the key presets behind ``--keys-preset``, and overriding a song's
drums. The parser, argument normalization and the other song overrides are
covered by test_seam.py and test_vamp.py."""

import argparse
import json

import pytest

from musicgen import params
from musicgen.arrangement import build_events, build_spec
from musicgen.errors import InvalidPresetError
from musicgen.events import DrumHits
from musicgen.params import (
    build_parser, load_key_presets, resolve_keys_preset, song_overrides_from_args)


@pytest.fixture
def presets_file(tmp_path, monkeypatch):
    path = tmp_path / "keys_presets.json"
    monkeypatch.setattr(params, "KEY_PRESETS_PATH", path)
    monkeypatch.setattr(params, "_KEY_PRESETS_CACHE", None)

    def write(presets):
        path.write_text(json.dumps({"presets": presets}))
        return load_key_presets(force_reload=True)
    return write


def test_the_bundled_presets_load_once():
    presets = load_key_presets()
    assert presets and presets is load_key_presets()
    assert all(seq and all(isinstance(k, str) for k in seq) for seq in presets.values())


def test_a_preset_is_a_list_of_keys(presets_file):
    assert presets_file({"plain": [" C ", "", "G", 3]}) == {"plain": ["C", "G"]}


def test_a_preset_can_be_explicit_keys(presets_file):
    assert presets_file({"k": {"keys": ["C", "F"], "preview": ["X"]}}) == {"k": ["C", "F"]}


def test_blocks_are_expanded_by_their_repeat(presets_file):
    assert presets_file({"b": {"blocks": [
        {"sequence": ["C", "F"], "repeat": 2},
        ["G"],                                   # a bare sequence plays once
        {"sequence": ["Am"], "repeat": 0},       # at least once
        {"sequence": ["x"], "repeat": "lots"},   # a non-number repeat is once
        {"sequence": "not a list"}, {"sequence": ["", " "]},   # skipped
    ]}}) == {"b": ["C", "F", "C", "F", "G", "Am", "x"]}


def test_a_preview_is_the_fallback(presets_file):
    assert presets_file({"p": {"preview": ["D", "A"]}}) == {"p": ["D", "A"]}


@pytest.mark.parametrize("payload", [
    {"keys": "C,G"}, {"blocks": "nope"}, {"blocks": [{"sequence": []}]}, {"other": 1},
    "C,G", [], ["", "  "]])
def test_unusable_presets_are_dropped(presets_file, payload):
    assert presets_file({"bad": payload}) == {}


def test_no_presets_file_means_no_presets(tmp_path, monkeypatch):
    monkeypatch.setattr(params, "KEY_PRESETS_PATH", tmp_path / "missing.json")
    monkeypatch.setattr(params, "_KEY_PRESETS_CACHE", None)   # restored afterwards
    assert load_key_presets() == {}


def test_resolve_keys_preset_fills_in_the_keys(presets_file):
    presets_file({"loop": ["C::maj7", "F::maj7"]})
    args = argparse.Namespace(keys=None, keys_preset="loop")
    assert resolve_keys_preset(args) == "loop"
    assert args.keys == "C::maj7,F::maj7"


def test_resolve_keys_preset_without_a_preset_does_nothing():
    args = argparse.Namespace(keys="C", keys_preset=None)
    assert resolve_keys_preset(args) is None and args.keys == "C"


def test_an_unknown_preset_is_an_error(presets_file):
    presets_file({})
    with pytest.raises(InvalidPresetError, match="Unknown keys preset 'nope'"):
        resolve_keys_preset(argparse.Namespace(keys=None, keys_preset="nope"))


# --- overriding a song ------------------------------------------------------------

@pytest.mark.parametrize("perc", [
    {"main": "qb"}, {"main_key": "funk:4/4:med"}, {"stages": ["4:qb"]}])
def test_no_perc_silences_however_a_song_chose_its_groove(perc):
    args = build_parser().parse_args(["--no-perc"])
    overrides = song_overrides_from_args(args, lambda dest: dest == "no_perc")
    spec = build_spec({"defaults": {"perc": perc}, "sections": [{"name": "a", "keys": "C"}]},
                      overrides=overrides)
    assert not [e for e in build_events(spec)[0] if isinstance(e, DrumHits)]


def test_clearing_a_songs_library_groove_plays_its_pattern():
    args = build_parser().parse_args([])      # perc_main_key None, as the rack posts "none"
    overrides = song_overrides_from_args(args, lambda dest: dest == "perc_main_key")
    spec = build_spec({"defaults": {"perc": {"main": "wb", "main_key": "funk:4/4:med"}},
                       "sections": [{"name": "a", "keys": "C", "bars": 1}]}, overrides=overrides)
    assert len([e for e in build_events(spec)[0] if isinstance(e, DrumHits)]) == 1
