"""param_schema: the bridge between JSON specs and the CLI parser. Inbound,
a spec becomes the engine's argparse namespace; outbound, every controllable
flag becomes a control the web rack renders. Both are derived from
build_parser, so the UI can never silently drop a real control."""

import pytest

from musicgen.errors import SpecError
from musicgen.web import param_schema
from musicgen.web.param_schema import (
    HIDDEN_PARAMS, ParameterSchema, namespace_from_spec, parameter_schema)
from musicgen.params import build_parser

DEFAULTS = vars(build_parser().parse_args([]))
SCHEMA = {p["name"]: p for p in parameter_schema()}


# --- outbound: the rack's parameter list ------------------------------------------

def test_every_parser_flag_is_a_control_except_the_hidden_ones():
    # HIDDEN_PARAMS is the deliberate baggage cut (controllability-audit.md).
    assert set(SCHEMA) == set(DEFAULTS) - HIDDEN_PARAMS


def test_hidden_params_still_work_as_spec_keys():
    # The CLI and song YAML still use them.
    assert HIDDEN_PARAMS <= set(DEFAULTS)
    assert namespace_from_spec({"no_play": True}).no_play is True


def test_every_entry_is_complete_and_carries_its_default():
    for name, p in SCHEMA.items():
        assert p["kind"] and p["control"] and p["group"] and p["help"], name
        assert p["flag"].startswith("--"), name
        assert p["default"] == DEFAULTS[name], name


@pytest.mark.parametrize("name, kind, control", [
    ("keys", "str", "text"),
    ("chords", "multichoice", "chips"),
    ("bpm", "int", "slider"),
    ("seconds", "float", "slider"),
    ("split_stems", "bool", "toggle"),
    ("chord_fill_rate", "float", "knob"),
    ("perc_interrupters", "list", "taglist"),
])
def test_kinds_and_controls(name, kind, control):
    assert (SCHEMA[name]["kind"], SCHEMA[name]["control"]) == (kind, control)


def test_annotations_add_ranges_and_placement():
    seconds = SCHEMA["seconds"]
    assert (seconds["group"], seconds["min"], seconds["max"]) == ("Engine", 4, 600)


@pytest.mark.parametrize("kind, choices, control", [
    ("bool", None, "toggle"), ("multichoice", ["a"], "chips"),
    ("choice", ["a", "b"], "segmented"), ("choice", list("abcde"), "dropdown"),
    ("int", None, "slider"), ("float", None, "knob"), ("list", None, "taglist"),
    ("str", None, "text"),
])
def test_an_unannotated_flag_gets_a_control_for_its_kind(kind, choices, control):
    assert ParameterSchema._default_control(kind, choices) == control


def test_an_unannotated_flag_still_appears_under_more(monkeypatch):
    monkeypatch.setattr(param_schema, "PARAM_ANNOTATIONS", {})
    by_name = {p["name"]: p for p in parameter_schema()}
    assert set(by_name) == set(SCHEMA)
    assert by_name["keys"]["group"] == "More"


def test_the_dead_fluidsynth_knobs_are_gone():
    # gain/reverb/chorus/poly did nothing; render.py owns audio rendering.
    assert not {"gain", "reverb", "chorus", "poly"} & set(SCHEMA)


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


def test_the_class_backs_the_module_functions():
    assert ParameterSchema().specs() == parameter_schema()
    assert ParameterSchema.coerce(None, "x") == "x"


@pytest.mark.parametrize("spec, says", [
    ({"satb_style": "statik"}, "satb_style: 'statik' isn't one of .* Did you mean 'static'"),
    ({"chords": ["triads", "sevnths"]}, "chords: 'sevnths' isn't one of .* Did you mean 'sevenths'"),
])
def test_a_value_outside_the_choices_is_an_error(spec, says):
    with pytest.raises(SpecError, match=says):
        namespace_from_spec(spec)
