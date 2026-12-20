"""What the theory skills (.claude/skills) say about chords is what the engine
plays: every chord in them exists, and their tables come out as written."""

import importlib.util
import re
from pathlib import Path

import pytest

from musicgen.chord_tokens import parse_colon_key_token
from musicgen.melody import parse_melody

SKILLS = Path(__file__).resolve().parents[1] / ".claude" / "skills"
NOTES = "C Db D Eb E F Gb G Ab A Bb B".split()
CHORD = re.compile(r"(?<![\w:])[A-G][b#]?m?:\d*:[\w#-]+(?:/[A-G][b#]?)?")


def _script(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, SKILLS / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


voices, rows = _script("harmony/voices.py"), _script("post-tonal/rows.py")


def _pcs(token):
    chord = parse_colon_key_token(token)
    return set(chord.pcs) | ({chord.bass_pc} - {None})


def _sounding(keys):
    """The notes of each chord, as the four voices play it."""
    return [{NOTES[note % 12] for note in notes.values()} for _, _, notes in voices.voiced(keys)]


@pytest.mark.parametrize("page", sorted(SKILLS.rglob("*.md")), ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_every_chord_in_a_skill_exists(page):
    for token in CHORD.findall(page.read_text(encoding="utf-8")):
        parse_colon_key_token(token)


def _table(page, columns):
    for line in (SKILLS / page).read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == columns and cells[1].startswith("`"):
            yield cells


SUSPENSIONS = [row for row in _table("voice-leading/SKILL.md", 3) if " → " in row[2]]


def test_the_suspensions_are_found():
    assert len(SUSPENSIONS) == 8


@pytest.mark.parametrize("name, keys, line", SUSPENSIONS)
def test_a_suspension_resolves_as_written(name, keys, line):
    suspended, resolution = line.split(" → ")
    first, second = _sounding(keys.strip("`"))
    assert suspended in first and suspended not in second
    assert resolution in second
    assert (NOTES.index(suspended) - NOTES.index(resolution)) % 12 in (1, 2)  # down a step


@pytest.mark.parametrize("token, degrees", {   # semitones above the bass note
    "D::min7/G": {0, 2, 5, 7, 10}, "F::maj7/G": {0, 2, 5, 9, 10}, "F::minadd6/G": {0, 1, 5, 7, 10},
    "Ab::minadd6/G": {0, 1, 4, 8, 10}, "Db::7/G": {0, 1, 4, 6, 10}, "E::maj/C": {0, 4, 8, 11},
    "G::maj7/C": {0, 2, 6, 7, 11}, "F::mmaj7/D": {0, 2, 3, 6, 10}}.items())
def test_a_chord_without_a_name_is_spelled_right(token, degrees):
    assert f"`{token}`" in (SKILLS / "harmony/SKILL.md").read_text(encoding="utf-8")
    bass = parse_colon_key_token(token).bass_pc
    assert {(pc - bass) % 12 for pc in _pcs(token)} == degrees


def test_four_voices_leave_out_what_the_skill_says():
    alt, sharp_nine = _sounding("G::7alt")[0], _sounding("G::7#9")[0]
    assert alt == sharp_nine == {"G", "B", "F", "Bb"}
    assert "E" not in _sounding("G::13")[0]


def test_the_top_voice_never_repeats_a_note():
    tops = [notes["soprano"] for _, _, notes in voices.voiced("C::maj7, A::min7, F::maj7, E::min7, C::maj9")]
    assert all(a != b for a, b in zip(tops, tops[1:]))


def test_a_row_has_its_four_forms():
    row = [NOTES.index(n) for n in "Bb E Gb Eb F A D Db G Ab B C".split()]
    forms = rows.forms(row)
    assert forms["I"][:4] == [NOTES.index(n) for n in ("Bb", "E", "D", "F")]
    assert forms["R"] == row[::-1] and forms["RI"] == forms["I"][::-1]
    assert all(sorted(form) == list(range(12)) for form in forms.values())
    assert len(parse_melody(rows.tokens(row))) == 12
    assert "notes 5-7: D::min" in rows.chords(row, 3)
