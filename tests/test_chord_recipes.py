"""Pins library.chord_recipes.recipe_catalog(): every recipe with its family, notes and
description, as the instrument's chord picker and the chord reference show them."""

from library.chord_recipes import CHORD_RECIPES, recipe_catalog


def test_recipe_catalog_covers_every_recipe():
    catalog = recipe_catalog()
    names = {r["name"] for r in catalog}
    assert names == set(CHORD_RECIPES)


def test_recipe_catalog_intervals_match_source():
    catalog = {r["name"]: r for r in recipe_catalog()}
    for name, intervals in CHORD_RECIPES.items():
        assert catalog[name]["intervals"] == intervals


def test_recipe_catalog_has_categories_and_notes():
    catalog = recipe_catalog()
    for r in catalog:
        assert r["category"]
        assert len(r["notes"]) == len(r["intervals"])
        assert all(n in {"C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"} for n in r["notes"])


def test_recipe_catalog_known_entries():
    catalog = {r["name"]: r for r in recipe_catalog()}
    assert catalog["maj"]["category"] == "Triads"
    assert catalog["maj"]["notes"] == ["C", "E", "G"]
    assert catalog["min7"]["description"] == "Minor 7"


def test_the_instrument_and_the_chord_reference_name_the_same_families():
    """The chord cards' quality picker once showed a code comment, "Keep prior special
    mode name for compatibility", as a family, and named every family differently from
    the chord reference."""
    from tools.chord_reference import build_catalog

    reference = build_catalog()
    picker = {r["name"]: r["category"] for r in recipe_catalog()}
    assert picker == {name: r["category"] for name, r in reference["recipes"].items()}
    families = list(dict.fromkeys(r["category"] for r in recipe_catalog()))
    assert families == [c["title"] for c in reference["categories"]]
    assert picker["lyd-dom"] == "Colours & utilities"


def _pcs(intervals, root=0):
    return {(root + i) % 12 for i in intervals}


def test_the_famous_chords_are_their_namesakes():
    # So What: three fourths capped by a major third, from the root up.
    so_what = CHORD_RECIPES["so_what"]
    assert [b - a for a, b in zip(so_what, so_what[1:])] == [5, 5, 5, 4]
    # Petrushka: C major and F-sharp major, a tritone apart.
    assert _pcs(CHORD_RECIPES["petrushka"]) == _pcs([0, 4, 7]) | _pcs([0, 4, 7], root=6)
    # The Augurs of Spring: E-flat 7 over an E (F-flat) major triad.
    assert _pcs(CHORD_RECIPES["augurs"]) == _pcs([0, 4, 7]) | _pcs([0, 4, 7, 10], root=11)
