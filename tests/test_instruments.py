"""musicgen.instruments: the General MIDI catalog and families, the short
aliases, and resolving any spelling of an instrument to its program."""

import pytest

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
    ("42", 42), ("0", 0), ("200", 127),             # numbers, clamped
    ("epiano", 4), ("EPiano", 4), (" strings ", 48),  # short aliases
    ("Electric Piano 1", 4), ("tenor sax", 66),     # full GM names, any case
    ("not-a-real-instrument", 0),                   # unknown: Acoustic Grand
])
def test_resolve_instrument(arg, program):
    assert resolve_instrument(arg) == program


def test_every_alias_is_a_gm_program():
    assert all(0 <= p <= 127 for p in GM_ALIASES.values())
