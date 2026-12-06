"""musicgen.recipes: the chord-recipe catalog, loaded once from
library/chord_recipes.py and cleaned on the way in."""

import pytest

from musicgen.recipes import RecipeCache, get_chord_recipe, load_chord_recipes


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
