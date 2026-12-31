"""The operators every notation shares (musicgen.operators, ADR-0004): token*N, [..]*N and
[..]=d, a group fitted to a duration (a tuplet), in melodies, drum patterns, chord rhythms
and chord charts alike, and nothing written before them read any differently."""

import json
import re
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from musicgen.chord_tokens import key_roots
from musicgen.errors import EmptyTokenError, InvalidDurationError, TokenSyntaxError
from musicgen.melody import parse_melody, parse_single_melody_token
from musicgen.percussion.tokens import (
    parse_chord_interrupters, parse_pattern, parse_single_token)

REPO = Path(__file__).resolve().parents[1]


def beats(notes):
    return [note.beats for note in notes]


# --- a group fitted to a duration -----------------------------------------------------

def test_a_triplet_is_three_eighths_in_a_quarter_in_every_language():
    assert beats(parse_melody("[e5 e3 e1]=q")) == pytest.approx([1 / 3] * 3)
    assert [b for b, _ in parse_pattern("[eb,eg,eg]=q")] == pytest.approx([1 / 3] * 3)
    assert [b for b, _, _ in parse_chord_interrupters(["[qc,qc,qc]=h"])[0]] == \
        pytest.approx([2 / 3] * 3)


def test_a_group_keeps_its_proportions_and_its_tokens_their_own_repeats():
    assert beats(parse_melody("[q1 e2 e3*2]=h.")) == pytest.approx([1.2, 0.6, 0.6, 0.6])
    assert beats(parse_melody("[s1 s2 s3 s4 s5]=q")) == pytest.approx([0.2] * 5)  # quintuplet
    assert beats(parse_melody("[e1 e2 e3]=q.")) == pytest.approx([0.5] * 3)       # dotted


def test_a_fitted_group_can_be_repeated_and_groups_nest():
    assert beats(parse_melody("[e1 e2 e3]=q*4")) == pytest.approx([1 / 3] * 12)
    # an inner triplet in a quarter, then an eighth, all fitted to a half
    assert beats(parse_melody("[[e1 e2 e3]=q e4]=h")) == pytest.approx([4 / 9] * 3 + [2 / 3])
    assert [b for b, _ in parse_pattern("[[eb,eg,eg]=q,qc]=w")] == pytest.approx([2 / 3] * 3 + [2])
    assert len(parse_chord_interrupters(["[[ec,ec,ec]=q,qr]*2"])[0]) == 8


def test_the_notes_of_a_fitted_group_are_marked_for_swing_to_leave_alone():
    notes = parse_melody("q1 [e1 e2 e3]=q q5")
    assert [n.straight for n in notes] == [False, True, True, True, False]
    hits = parse_pattern("qb,[eb,eg,eg]=q")
    assert [[h.straight for h in step] for _, step in hits] == [[False], [True], [True], [True]]
    assert [s for _, _, s in parse_chord_interrupters(["hc,[qc,qc,qc]=h"])[0]] == \
        [False, True, True, True]


def test_six_hundred_triplets_end_exactly_on_beat_six_hundred():
    when = 0.0
    for note in parse_melody("[e1 e2 e3]=q*600"):
        when += note.beats
    assert when == 600.0
    # each note of a septuplet is within a tick of where it belongs
    at, written = 0.0, Fraction(0)
    for note in parse_melody("[s1 s2 s3 s4 s5 s6 s7]=q*50"):
        at += note.beats
        written += Fraction(1, 7)
        assert abs(Fraction(at) - written) < Fraction(1, 480)
    assert at == 50.0


# --- what it says when something's wrong ----------------------------------------------

@pytest.mark.parametrize("text, error, said", [
    ("[e1 e2]=", InvalidDurationError, "the length after = is one of w h q e s t, dotted or not"),
    ("[e1 e2]=x", InvalidDurationError, "'[e1 e2]=x': the length after ="),
    ("[]=q", EmptyTokenError, "Empty group in '[]'"),
    ("e1=q", TokenSyntaxError, "follows a group in brackets"),
    ("[e1 e2", TokenSyntaxError, "has no ']' to close it, in the melody"),
])
def test_a_melody_says_what_is_wrong(text, error, said):
    with pytest.raises(error, match=re.escape(said)):
        parse_melody(text)


@pytest.mark.parametrize("text, said", [
    ("[eb,eg]=q.", "the length after = is one of w h q e s t, like =q."),  # no dots in drums
    ("[eb,eg]=", "the length after = is one of"),
    ("[]=q", "Empty group"),
])
def test_a_drum_pattern_says_what_is_wrong(text, said):
    with pytest.raises(TokenSyntaxError, match=re.escape(said)):
        parse_pattern(text)


def test_a_chord_chart_says_it_has_no_durations():
    with pytest.raises(TokenSyntaxError, match="a chord chart has no durations"):
        key_roots("[C::maj7, G::7]=h")


def test_a_drum_tokens_own_modifiers_can_hold_commas_and_equals():
    [(length, [hit])] = parse_pattern("qb[vel=5,prob0.5]")
    assert (length, hit.vel_offset, hit.probability) == (1.0, 5, 0.5)
    assert len(parse_pattern("qb[vel+5],eg*3")) == 4


# --- nothing written before reads any differently -------------------------------------

def _written() -> dict[str, set[str]]:
    """Every chart, drum pattern, chord rhythm and melody in the songs, the demos and the
    percussion library."""
    found: dict[str, set[str]] = {"keys": set(), "drums": set(), "rhythms": set(),
                                  "melodies": set()}

    def walk(value, key=""):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
        elif isinstance(value, str) and value.strip():
            if key in ("keys",):
                found["keys"].add(value)
            elif key in ("main", "interrupters", "perc_main", "perc_interrupters"):
                found["drums"].add(value)
            elif key in ("stages", "perc_stages"):
                found["drums"].update(p for p in value.partition(":")[2].split("|")
                                      if p.strip() and not p.strip().startswith("@"))
            elif key == "chord_interrupters":
                found["rhythms"].add(value)
            elif key in ("melody", "motif", "lead_motif"):
                found["melodies"].add(value)

    for song in (REPO / "songs").glob("*.yml"):
        walk(yaml.safe_load(song.read_text()))
    walk(json.loads((REPO / "library" / "demos.json").read_text()))
    walk(json.loads((REPO / "library" / "percussion_library.json").read_text())["groups"])
    return found


def _as_before(text: str, sep: str | None, groups: bool = True) -> list[str]:
    """Tokens split as the notations split them before the shared expander, with a
    token's *N and a group's [..]*N played out."""
    if groups:
        between = " " if sep is None else sep
        text = re.sub(r"\[([^\]]*)\]\*(\d+)",
                      lambda m: (between + m[1] + between) * int(m[2]), text.replace("|", " "))
    if sep is None:
        parts = text.split()
    else:
        parts, depth, cur = [], 0, ""
        for ch in text:
            depth += (ch == "[") - (ch == "]")
            if ch == sep and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
        parts.append(cur)
    out = []
    for part in (p.strip() for p in parts if p.strip()):
        base, star, count = part.rpartition("*") if "*" in part else (part, "", "")
        out += [base.strip()] * int(count) if star else [part]
    return out


def test_everything_written_so_far_reads_as_it_did():
    found = _written()
    assert all(found.values())
    assert not any("=" in t.split("[")[0] or t.lstrip().startswith("[")
                   for kind in ("drums", "rhythms") for t in found[kind])
    for text in found["melodies"]:
        assert parse_melody(text) == [parse_single_melody_token(t) for t in _as_before(text, None)]
    for text in found["drums"]:
        assert parse_pattern(text) == [parse_single_token(t)
                                       for t in _as_before(text, ",", groups=False)]
    for text in found["rhythms"]:
        assert [(b, f) for b, f, _ in parse_chord_interrupters([text])[0]] == \
            [(parse_chord_interrupters([t])[0][0][:2]) for t in _as_before(text, ",")]
    for text in found["keys"]:
        assert key_roots(text) == [key_roots(t)[0] for t in _as_before(text, ",")]
