"""settings: the one table of generation settings, and what happens to a number
past its limits: it moves to the nearest one, and a warning says so."""

import argparse
import re
from pathlib import Path

import pytest

from musicgen.params import build_parser
from musicgen.settings import SETTINGS, Number, clamp, clamp_settings, help_text, read_value

NUMBERS = [s for s in SETTINGS if isinstance(s.kind, Number)]


def test_names_and_flags_are_unique():
    assert len({s.name for s in SETTINGS}) == len({s.option for s in SETTINGS}) == len(SETTINGS)


def test_every_setting_is_a_flag_with_its_default():
    args = vars(build_parser().parse_args([]))
    assert args == {s.name: s.default for s in SETTINGS}


def test_every_default_is_a_value_the_setting_takes():
    for s in SETTINGS:
        assert read_value(s, s.default) == s.default, s.name


def test_parsing_never_changes_the_table():
    args = build_parser().parse_args(["--voice-instrument", "bass=bass"])
    args.chords.append("sus")
    assert build_parser().parse_args([]).voice_instrument == []
    assert build_parser().parse_args([]).chords == ["triads"]


def test_an_on_by_default_flag_can_be_turned_off():
    assert build_parser().parse_args(["--no-split-stems"]).split_stems is False


def test_a_dial_stays_within_the_hard_limits():
    for s in NUMBERS:
        for stop in (s.rack.low, s.rack.high):
            assert stop is None or clamp(s.kind, stop) == stop, s.name


@pytest.mark.parametrize("name, value, used, warning", [
    ("swing", 5.0, 0.75, "swing: 5 is above the maximum, using 0.75."),
    ("swing", -0.1, 0.0, "swing: -0.1 is below the minimum, using 0."),
    ("bpm", 0, 20, "bpm: 0 is below the minimum, using 20."),
    ("pan_spread", float("inf"), 1.0, "pan_spread: inf is above the maximum, using 1."),
    ("counterpoint_step", 0.0, 0.1, "counterpoint_step: 0 is below the minimum, using 0.1."),
    ("instrument", "300", "127", "instrument: 300 is above the maximum, using 127."),
    ("instrument", "-1", "0", "instrument: -1 is below the minimum, using 0."),
    ("lead_instrument", "128", "127", "lead_instrument: 128 is above the maximum, using 127."),
    ("voice_instrument", ["bass=500", "alto=sax"], ["bass=127", "alto=sax"],
     "voice_instrument: 500 is above the maximum, using 127."),
])
def test_out_of_range_moves_to_the_nearest_limit_and_says_so(name, value, used, warning):
    args = argparse.Namespace(**{name: value})
    assert clamp_settings(args) == [warning]
    assert getattr(args, name) == used


def test_values_in_range_are_left_alone():
    args = build_parser().parse_args([])
    before = dict(vars(args))
    assert clamp_settings(args) == [] and vars(args) == before


def test_the_cli_reference_is_up_to_date():
    # docs/reference/cli-reference.md is captured from --help.
    def squash(text):
        return re.sub(r"\s+", "", text)  # argparse wraps anywhere, even at hyphens
    page = squash(Path("docs/reference/cli-reference.md").read_text(encoding="utf-8"))
    stale = [s.name for s in SETTINGS if s.option not in page or squash(help_text(s, "cli")) not in page]
    assert stale == []


def test_a_help_names_other_settings_as_the_place_it_is_read_does():
    """On the rack a control's help names another by its label, on the command line by
    its flag. It once said "the interrupters" and "split stems" in the Editor, where they
    are Fills and Separate tracks."""
    from musicgen.web.param_schema import parameter_schema

    named = {s.name: re.findall(r"\{(\w+)\}", s.help) for s in SETTINGS}
    assert [ref for refs in named.values() for ref in refs if ref not in {s.name for s in SETTINGS}] == []
    on_rack = {p["name"]: p["help"] for p in parameter_schema()}
    assert on_rack["perc_intr_keys"].startswith("Percussion-library grooves whose fills join Fills ")
    assert on_rack["pan_spread"].endswith("Needs Separate tracks.")
    by_flag = {s.name: help_text(s, "cli") for s in SETTINGS}
    assert by_flag["pan_spread"].endswith("Needs --split-stems.")
    engine_words = re.compile(r"(?i)\b(interrupters?|split stems|perc|the keys|random roots|fill curve)\b")
    assert {name: text for name, text in on_rack.items() if engine_words.search(text)} == {}
    assert [name for name, text in {**on_rack, **by_flag}.items() if "{" in text] == []


@pytest.mark.parametrize("seconds, used", [(1e9, 5400), (float("inf"), 5400), (5401, 5400), (5400, 5400)])
def test_a_length_is_capped_at_the_limit(seconds, used):
    args = argparse.Namespace(seconds=seconds)
    clamp_settings(args)
    assert args.seconds == used
