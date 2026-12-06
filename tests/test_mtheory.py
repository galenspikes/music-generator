"""mtheory: the music-theory primitives everything else stands on. Note
names and pitch classes, key names, voice ranges and register helpers,
durations, the General MIDI instruments, and the chord-recipe catalog."""

import dataclasses

import pytest

import mtheory as M
from errors import EmptyTokenError, InvalidKeyError
from mtheory import (GM_ALIASES, GM_CATALOG, GM_FAMILIES, ChordDef, RecipeCache,
                     clamp_to_range, get_chord_recipe, load_chord_recipes,
                     nearest_in_register, parse_key_name, resolve_instrument)


# --- notes and keys -----------------------------------------------------------------

@pytest.mark.parametrize("names, pc", [
    (("C", "B#"), 0), (("C#", "Db"), 1), (("D",), 2), (("D#", "Eb"), 3),
    (("E", "Fb"), 4), (("F", "E#"), 5), (("F#", "Gb"), 6), (("G",), 7),
    (("G#", "Ab"), 8), (("A",), 9), (("A#", "Bb"), 10), (("B", "Cb"), 11),
])
def test_every_spelling_has_its_pitch_class(names, pc):
    assert {M.NOTE_TO_PC[n] for n in names} == {M.pc(n) for n in names} == {pc}
    assert {v for v in M.NOTE_TO_PC.values()} == set(range(12))


def test_pc_rejects_an_unknown_name():
    with pytest.raises(KeyError):
        M.pc("H")


@pytest.mark.parametrize("name, expected", [
    ("C", (0, False)), ("G", (7, False)), ("Eb", (3, False)), ("F#", (6, False)),
    ("Gm", (7, True)), ("Bbm", (10, True)), ("F#m", (6, True)),
    ("E♭", (3, False)), ("C♯m", (1, True)),   # unicode accidentals
    ("  Am  ", (9, True)),
])
def test_parse_key_name(name, expected):
    assert parse_key_name(name) == expected


@pytest.mark.parametrize("bad, error", [
    ("", EmptyTokenError), ("   ", EmptyTokenError),
    ("H", InvalidKeyError), ("Cmaj", InvalidKeyError), ("c", InvalidKeyError),
    ("Gmin", InvalidKeyError),  # only a bare 'm' marks minor here
])
def test_parse_key_name_rejects_what_it_cannot_read(bad, error):
    with pytest.raises(error):
        parse_key_name(bad)


def test_durations_halve_from_whole_to_32nd():
    assert list(M.DUR_MAP.items()) == [("w", 4.0), ("h", 2.0), ("q", 1.0), ("e", 0.5),
                                       ("s", 0.25), ("t", 0.125)]


# --- chords ------------------------------------------------------------------------

def test_a_chord_def_is_an_immutable_value():
    chord = ChordDef(root_pc=0, pcs=(0, 4, 7))
    assert (chord.bass_pc, chord.label) == (None, None)
    assert chord == ChordDef(0, (0, 4, 7)) and len({chord, ChordDef(0, (0, 4, 7))}) == 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        chord.root_pc = 1


# --- voices and registers -------------------------------------------------------------

def test_the_four_voices_have_overlapping_ranges_from_high_to_low():
    assert M.VOICE_ORDER == ("soprano", "alto", "tenor", "bass")
    ranges = [M.VOICE_RANGE_MAP[v] for v in M.VOICE_ORDER]
    assert ranges == [M.SOP_RANGE, M.ALTO_RANGE, M.TENOR_RANGE, M.BASS_RANGE]
    for (lo_hi, hi_hi), (lo_lo, hi_lo) in zip(ranges, ranges[1:]):
        assert lo_lo < lo_hi < hi_lo < hi_hi   # each voice sits a little lower


def test_the_channels():
    assert (M.CHORD_CH, M.LEAD_CH, M.DRUM_CH) == (0, 4, 9)


@pytest.mark.parametrize("note, expected", [
    (54, 54), (48, 48), (60, 60),        # in range, boundaries included
    (30, 54), (6, 54),                   # up by octaves
    (80, 56), (104, 56),                 # down by octaves
])
def test_clamp_to_range_moves_by_octaves(note, expected):
    assert clamp_to_range(note, 48, 60) == expected


@pytest.mark.parametrize("target, expected", [
    (60, 60), (48, 48), (72, 72),   # in the register: unchanged
    (10, 46), (29, 41), (40, 40),   # below it
    (90, 78), (100, 76),            # above it
])
def test_nearest_in_register_is_the_clamped_notes_octave_nearest_the_target(
        target, expected):
    # Distance wins over the register (candidates are the clamped note and an
    # octave either side), so the result can land outside it: callers that
    # need the register clamp afterwards.
    assert nearest_in_register(target, 48, 72) == expected
    assert expected % 12 == target % 12


# --- General MIDI instruments ---------------------------------------------------------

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
    assert M._gm_family(128) == "Other"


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


# --- chord recipes --------------------------------------------------------------------

def test_recipes_are_loaded_once():
    assert load_chord_recipes() is load_chord_recipes()
    assert load_chord_recipes(force_reload=True) == load_chord_recipes()


@pytest.mark.parametrize("name, tones", [
    ("maj", [0, 4, 7]), ("min7", [0, 3, 7, 10]), ("MAJ7", [0, 4, 7, 11])])
def test_get_chord_recipe_is_case_insensitive(name, tones):
    assert get_chord_recipe(name) == tones


def test_get_chord_recipe_hands_out_a_copy():
    get_chord_recipe("maj").append(99)
    assert get_chord_recipe("maj") == [0, 4, 7]


@pytest.mark.parametrize("name", ["", None, "nonexistent_chord_xyz"])
def test_an_unknown_recipe_is_none(name):
    assert get_chord_recipe(name) is None


def test_a_recipe_file_is_cleaned_on_load(tmp_path):
    path = tmp_path / "recipes.py"
    path.write_text("CHORD_RECIPES = {'Maj': [0, '4', 7.0], 'odd': [0, 'x', 3],"
                    " 'empty': ['x'], 'notalist': 3, 5: [0]}")
    cache = RecipeCache(path)
    assert cache.load() == {"Maj": (0, 4, 7), "maj": (0, 4, 7), "odd": (0, 3)}
    assert cache.get("MAJ") == [0, 4, 7]


def test_a_missing_recipe_file_is_an_empty_catalog(tmp_path):
    assert RecipeCache(tmp_path / "none.py").load() == {}


@pytest.mark.parametrize("source, match", [
    ("CHORD_RECIPES = [1, 2]", "must define CHORD_RECIPES"),
])
def test_a_malformed_recipe_file_is_an_error(tmp_path, source, match):
    path = tmp_path / "recipes.py"
    path.write_text(source)
    with pytest.raises(RuntimeError, match=match):
        RecipeCache(path).load()


def test_a_recipe_file_that_cannot_be_imported_is_an_error(tmp_path):
    path = tmp_path / "recipes.txt"   # no loader for this suffix
    path.write_text("CHORD_RECIPES = {}")
    with pytest.raises(RuntimeError, match="Could not import"):
        RecipeCache(path).load()
