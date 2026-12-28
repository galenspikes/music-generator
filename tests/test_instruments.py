"""musicgen.instruments: the General MIDI catalog and families, the short
aliases, and resolving any spelling of an instrument to its program."""

import pytest

from musicgen.errors import SpecError
from musicgen.instruments import (GM_ALIASES, GM_CATALOG, GM_FAMILIES, _gm_family,
                                  resolve_instrument)


def test_the_catalog_is_all_128_programs_in_order():
    assert [e["program"] for e in GM_CATALOG] == list(range(128))
    assert all(e["name"] for e in GM_CATALOG)


def test_the_families_partition_the_programs():
    covered = sorted(p for _, lo, hi in GM_FAMILIES for p in range(lo, hi))
    assert covered == list(range(128))
    assert {e["family"] for e in GM_CATALOG} == {name for name, _, _ in GM_FAMILIES}


@pytest.mark.parametrize("program, name, family", [
    (0, "Acoustic Grand Piano", "Piano"), (4, "Electric Piano 1", "Piano"),
    (19, "Church Organ", "Organ"), (32, "Acoustic Bass", "Bass"),
    (40, "Violin", "Strings"), (127, "Gunshot", "Sound Effects"),
])
def test_known_programs(program, name, family):
    assert GM_CATALOG[program] == {"program": program, "name": name, "family": family}


def test_a_program_outside_gm_has_no_family():
    assert _gm_family(128) == "Other"


@pytest.mark.parametrize("arg, program", [
    ("42", 42), ("0", 0), ("127", 127),             # program numbers
    ("epiano", 4), ("EPiano", 4), (" strings ", 48),  # short aliases
    ("Electric Piano 1", 4), ("tenor sax", 66),     # full GM names, any case
])
def test_resolve_instrument(arg, program):
    assert resolve_instrument(arg) == program


@pytest.mark.parametrize("arg, nearest", [
    ("epaino", "epiano"), ("Tenor Saxx", "tenor sax"), ("zzz", None), ("", None)])
def test_an_unknown_instrument_is_an_error_not_a_piano(arg, nearest):
    with pytest.raises(SpecError, match="Unknown instrument") as info:
        resolve_instrument(arg)
    assert ("Did you mean" in str(info.value)) == bool(nearest)
    assert nearest is None or f"'{nearest}'" in str(info.value)


@pytest.mark.parametrize("arg", ["128", "200", "-1", "12.5"])
def test_a_number_that_isnt_a_program_is_an_error_not_the_last_one(arg):
    # a song or the command line moves it to 0 or 127 first, and says so
    with pytest.raises(SpecError, match="a program number 0-127"):
        resolve_instrument(arg)


def test_every_alias_is_a_gm_program():
    assert all(0 <= p <= 127 for p in GM_ALIASES.values())
