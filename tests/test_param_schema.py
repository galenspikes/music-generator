"""param_schema: the web API's view of the settings table. Inbound, a spec
becomes the engine's namespace; outbound, every setting on the rack becomes a
control."""

import json

import pytest

from musicgen.errors import SpecError
from musicgen.params import build_parser
from musicgen.settings import SETTINGS
from musicgen.web.param_schema import namespace_from_spec, parameter_schema

DEFAULTS = vars(build_parser().parse_args([]))
SCHEMA = {p["name"]: p for p in parameter_schema()}


# --- outbound: the rack's parameter list ------------------------------------------

def test_every_setting_with_a_place_on_the_rack_is_a_control():
    assert list(SCHEMA) == [s.name for s in SETTINGS if s.rack]


def test_what_is_kept_off_the_rack():
    # Files, output and CLI plumbing; everything else the UI must show
    # (controllability-audit.md).
    assert {s.name for s in SETTINGS if not s.rack} == {
        "song", "vamp", "perc_lib", "out", "wav", "normalize", "play", "port", "sf2",
        "stems"}
    assert namespace_from_spec({"wav": True}).wav is True  # still a spec key


def test_every_entry_is_complete_and_carries_its_default():
    for name, p in SCHEMA.items():
        assert p["kind"] and p["control"] and p["group"] and p["help"], name
        assert p["flag"].startswith("--"), name
        assert p["default"] == DEFAULTS[name], name
    json.dumps(list(SCHEMA.values()))


def test_every_control_is_one_the_ui_has():
    # An unknown control falls back to a text box (random_roots once did).
    ui = open("webapp/frontend/src/controls.jsx", encoding="utf-8").read()
    assert [n for n, p in SCHEMA.items() if f'case "{p["control"]}":' not in ui] == []


@pytest.mark.parametrize("name, kind, control", [
    ("keys", "str", "text"),
    ("chords", "multichoice", "chips"),
    ("satb_style", "choice", "segmented"),
    ("bass_style", "choice", "dropdown"),  # more than four choices
    ("bpm", "int", "slider"),
    ("seconds", "float", "knob"),
    ("random_roots", "bool", "toggle"),
    ("chord_fill_rate", "float", "knob"),
    ("perc_interrupters", "list", "taglist"),
])
def test_kinds_and_controls(name, kind, control):
    assert (SCHEMA[name]["kind"], SCHEMA[name]["control"]) == (kind, control)


def test_a_dial_carries_its_travel_and_panel():
    seconds = SCHEMA["seconds"]
    assert (seconds["group"], seconds["min"], seconds["max"]) == ("Time", 4, 5400)
    assert seconds["log"] is True  # 4 s to an hour and a half turns by ratio
    assert "min" not in SCHEMA["keys"] and "log" not in SCHEMA["swing"]


# --- inbound: spec to namespace -----------------------------------------------------

def test_an_empty_spec_is_the_parsers_defaults():
    assert vars(namespace_from_spec({})) == DEFAULTS
    assert vars(namespace_from_spec(None)) == DEFAULTS


def test_unknown_keys_are_ignored():
    args = namespace_from_spec({"bpm": 90, "not_a_real_flag": 1})
    assert args.bpm == 90 and not hasattr(args, "not_a_real_flag")


@pytest.mark.parametrize("dest, value, expected", [
    ("bpm", "120", 120),
    ("seconds", "8", 8.0),
    ("split_stems", 1, True),
    ("split_stems", 0, False),
    ("perc_interrupters", "qk", ["qk"]),
    ("perc_interrupters", "", []),
    ("perc_interrupters", ["qk", 7], ["qk", "7"]),
    ("keys", "C::maj7", "C::maj7"),
    ("keys", None, None),
])
def test_values_are_coerced_to_the_flags_type(dest, value, expected):
    assert getattr(namespace_from_spec({dest: value}), dest) == expected


@pytest.mark.parametrize("spec, says", [
    ({"satb_style": "statik"}, "satb_style: 'statik' isn't one of .* Did you mean 'static'"),
    ({"bpm": "fast"}, "bpm should be a number, not 'fast'"),
    ({"seconds": float("nan")}, "seconds should be a number, not nan"),
    ({"chords": ["triads", "sevnths"]}, "chords: 'sevnths' isn't one of .* Did you mean 'sevenths'"),
])
def test_a_value_with_no_nearest_one_is_an_error(spec, says):
    with pytest.raises(SpecError, match=says):
        namespace_from_spec(spec)


def test_the_empty_chart_says_it_holds_home():
    from musicgen.ground import HOME
    assert SCHEMA["keys"]["empty"] == HOME.keys == "C::maj7"
    assert "empty" not in SCHEMA["chords"]  # only where empty plays something
