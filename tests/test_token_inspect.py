"""token_inspect: chord and percussion tokens described for the editors (the
chip strips under the harmony and percussion fields, and inline error
marking). Neither function raises: a bad input comes back as a result that
says what is wrong and where."""

import pytest

from musicgen.web.token_inspect import parse_keys, parse_perc


def chord(token):
    (c,) = parse_keys(token)["chords"]
    return c


# --- parse_keys: one chord ---------------------------------------------------------

def test_a_colon_token_is_described_in_full():
    # any bass, from an inversion or a slash, shows in the label
    assert chord("A:1:min7") == {
        "token": "A:1:min7", "label": "Amin7/C", "root": "A", "recipe": "min7",
        "inversion": 1, "bass": "C", "notes": ["C", "E", "G", "A"], "bare": False,
        "root_pc": 9, "pcs": [0, 4, 7, 9], "bass_pc": 0,
    }


@pytest.mark.parametrize("token, label, notes", [
    ("C::maj7", "Cmaj7", ["C", "E", "G", "B"]),
    ("Am::", "Amin", ["C", "E", "A"]),       # the recipe defaults to the root's quality
    ("C#::maj", "Dbmaj", ["Db", "F", "Ab"]),  # spelled with flats
    ("G::maj/C", "Gmaj/C", ["D", "G", "B"]),  # a slash bass is in the label
])
def test_labels_and_notes(token, label, notes):
    c = chord(token)
    assert (c["label"], c["notes"]) == (label, notes)


def test_pitch_classes_are_exposed_for_client_side_audio():
    # what the browser synth realizes into notes without re-parsing names
    c = chord("G::maj/C")
    assert (c["root_pc"], c["pcs"], c["bass_pc"], c["bass"]) == (7, [2, 7, 11], 0, "C")


@pytest.mark.parametrize("token, label, recipe, root_pc", [
    ("C", "C", None, 0), ("Gm", "Gm", None, 7), ("F#m", "Gbm", None, 6), ("Bb", "Bb", None, 10)])
def test_a_bare_root_has_no_notes_its_quality_comes_from_the_chord_families(
        token, label, recipe, root_pc):
    c = chord(token)
    assert c["bare"] and c["notes"] == [] and c["pcs"] == [] and c["bass_pc"] is None
    assert (c["label"], c["recipe"], c["root_pc"]) == (label, recipe, root_pc)


# --- parse_keys: a chart ------------------------------------------------------------

def test_chords_are_the_expanded_chart_and_total_counts_them():
    r = parse_keys("C*2, [F, G]*2")
    assert r["ok"] and r["error"] is None
    assert [c["label"] for c in r["chords"]] == ["C", "C", "F", "G", "F", "G"]
    assert r["total"] == 6


@pytest.mark.parametrize("keys", ["", "   ", None])
def test_an_empty_chart_has_no_chords(keys):
    # Not key_roots' fallback circle of fifths: an empty editor plays nothing.
    assert parse_keys(keys) == {"ok": True, "chords": [], "segments": [], "total": 0,
                                "error": None}


def test_segments_keep_the_charts_top_level_structure():
    (single, group) = parse_keys("C::maj7*2, [A, G]*16")["segments"]
    assert (single["type"], single["label"], single["reps"]) == ("chord", "Cmaj7", 2)
    assert (group["type"], group["reps"]) == ("group", 16)
    assert [c["label"] for c in group["chords"]] == ["A", "G"]


def test_an_error_points_at_the_offending_token():
    keys = "C::maj7, A::bogus, G::13"
    r = parse_keys(keys)
    assert (r["ok"], r["chords"], r["total"]) == (False, [], 0)
    assert "bogus" in r["error"] and "recipe" in r["suggestion"]
    assert r["error_index"] == 1
    start, end = r["error_span"]
    assert keys[start:end].strip() == "A::bogus"


def test_a_chord_symbol_says_under_the_chart_how_it_is_written():
    keys = "C::maj7, Dm7, G7"
    r = parse_keys(keys)
    assert r["error"] == "Bad key 'Dm7': write it D::min7, the root, two colons, then the chord's name."
    assert keys[slice(*r["error_span"])].strip() == "Dm7"
    assert "put a comma between them, D::min7, G::7." in parse_keys("Dm7 G7")["error"]


def test_a_nested_group_shows_its_chords_as_they_play():
    r = parse_keys("[C::maj7, [F::maj7, G::7]*2]*2, D::min7")
    assert r["ok"] and r["total"] == 11
    group, last = r["segments"]
    assert (group["reps"], [c["label"] for c in group["chords"]]) == (
        2, ["Cmaj7", "Fmaj7", "G7", "Fmaj7", "G7"])
    assert last["label"] == "Dmin7"


def test_an_error_inside_a_group_points_at_the_group():
    keys = "C, [F, ZZ]*2"
    r = parse_keys(keys)
    assert r["error_index"] == 1
    assert keys[slice(*r["error_span"])].strip() == "[F, ZZ]*2"
    assert "note names" in r["suggestion"]


# --- parse_perc ---------------------------------------------------------------------

def test_drum_tokens_name_their_hits():
    r = parse_perc("qb, eg, er")
    assert r == {"ok": True, "error": None, "suggestion": None, "tokens": [
        {"token": "qb", "ok": True, "dur": "q", "beats": 1.0, "rest": False,
         "hits": ["Bass Drum 1"]},
        {"token": "eg", "ok": True, "dur": "e", "beats": 0.5, "rest": False,
         "hits": ["Closed Hi-Hat"]},
        {"token": "er", "ok": True, "dur": "e", "beats": 0.5, "rest": True, "hits": []},
    ]}


def test_commas_inside_a_modifier_block_do_not_split_tokens():
    (first, second) = parse_perc("qk[vel+10,prob0.5]sh, qb")["tokens"]
    assert first["token"] == "qk[vel+10,prob0.5]sh" and len(first["hits"]) == 3
    assert second["hits"] == ["Bass Drum 1"]


def test_a_bad_token_is_flagged_and_the_rest_still_described():
    r = parse_perc("qb, q@, zb, qc")
    assert (r["ok"], [t["ok"] for t in r["tokens"]]) == (False, [True, False, False, True])
    assert r["error"] == r["tokens"][1]["error"]   # the first error is the result's
    assert "drum letters" in r["suggestion"].lower()


def test_chord_interrupters_are_chord_or_rest():
    r = parse_perc("ec, er, sC", kind="chord")
    assert r["ok"]
    assert [(t["dur"], t["beats"], t["rest"], t["hits"]) for t in r["tokens"]] == [
        ("e", 0.5, False, ["chord"]), ("e", 0.5, True, []), ("s", 0.25, False, ["chord"])]


@pytest.mark.parametrize("bad", ["xc", "qb"])
def test_bad_chord_interrupters_say_what_the_engine_says(bad):
    r = parse_perc(bad, kind="chord")
    assert not r["ok"] and r["suggestion"]
    assert r["error"].startswith(f"Bad chord interrupter token '{bad}'")


@pytest.mark.parametrize("kind, pattern", [("drums", "qb*2, [eb,eb,eb]=q"),
                                           ("chord", "qc*2, [ec,ec,ec]=q")])
def test_repeats_and_tuplets_are_played_out_one_chip_a_step(kind, pattern):
    r = parse_perc(pattern, kind=kind)
    assert r["ok"]
    assert [(t["token"], t["dur"]) for t in r["tokens"]] == (
        [(pattern.split(", ")[0], "q")] * 2 + [(pattern.split(", ")[1], "1/3")] * 3)
    # Thirds: Python 3.11 adds them to 3.0000000000000004, 3.12 to 3.0.
    assert sum(t["beats"] for t in r["tokens"]) == pytest.approx(3.0)


def test_a_group_with_a_mistake_in_it_is_one_bad_chip():
    r = parse_perc("qb, [eb,e@]=q, qc")
    assert [(t["token"], t["ok"]) for t in r["tokens"]] == [
        ("qb", True), ("[eb,e@]=q", False), ("qc", True)]


def test_an_empty_pattern_is_ok():
    assert parse_perc(None) == {"ok": True, "tokens": [], "error": None, "suggestion": None}
