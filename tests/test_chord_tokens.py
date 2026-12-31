"""The chord-token language (musicgen.chord_tokens): one colon token
``root[:inversion][:recipe][/bass]``, the ``*N`` repetition and ``[..]*N``
chain operators, and the expansion of a ``--keys`` list into keys.

These pin the grammar documented in docs/reference/token-grammar.md: run them
whenever a parser changes. The percussion tokens have their own file,
test_percussion_tokens.py; property-based checks live in
test_tokens_properties.py."""

import pytest

from musicgen.errors import (
    EmptyTokenError, InvalidBassError, InvalidKeyError, InvalidRecipeError, InvalidRepetitionError,
    TokenSyntaxError)
from musicgen.notes import ChordDef
from musicgen.chord_tokens import (
    key_roots, parse_chain_repetition, parse_colon_key_token, parse_repetition_token)

C, Db, D, Eb, E, F, Gb, G, Ab, A, Bb, B = range(12)

CIRCLE = ["C", "G", "D", "A", "E", "B", "Gb", "Db", "Ab", "Eb", "Bb", "F"]


# --- one colon token ------------------------------------------------------------

@pytest.mark.parametrize("token, root, pcs, bass", [
    # the recipe defaults to the root's quality
    ("C::", C, (C, E, G), None),
    ("C:", C, (C, E, G), None),
    ("Am::", A, (C, E, A), None),
    # an explicit recipe; pitch classes come back sorted
    ("C::maj7", C, (C, E, G, B), None),
    ("D::min7", D, (C, D, F, A), None),
    ("Am::maj", A, (Db, E, A), None),    # the recipe wins over the 'm'
    # accidentals
    ("C#::maj", Db, (Db, F, Ab), None),
    ("Db::maj", Db, (Db, F, Ab), None),
    ("Bb::maj", Bb, (D, F, Bb), None),
    # an inversion puts that chord tone in the bass, wrapping past the top
    ("C:0:maj", C, (C, E, G), C),
    ("C:1:maj", C, (C, E, G), E),
    ("C:2:maj", C, (C, E, G), G),
    ("C:3:maj", C, (C, E, G), C),
    ("Bbm:1:min7", Bb, (Db, F, Ab, Bb), Db),
    # a slash bass: a chord tone, or any note at all (a pedal)
    ("C::maj/G", C, (C, E, G), G),
    ("G::maj/C", G, (D, G, B), C),
    ("C::maj/F#", C, (C, E, G), Gb),
    ("C:1:maj/G", C, (C, E, G), G),      # the slash bass wins over the inversion
    # whitespace around the parts is ignored
    (" C :: maj / G ", C, (C, E, G), G),
])
def test_a_colon_token_is_a_chord(token, root, pcs, bass):
    chord = parse_colon_key_token(token)
    assert chord == ChordDef(root_pc=root, pcs=pcs, bass_pc=bass, label=token.strip(),
                             stack=chord.stack)


def test_a_chord_keeps_its_recipe_as_written():
    # dense voicing stacks it: fourths stay fourths, a 13th spreads upward
    assert parse_colon_key_token("D::quartal7").stack == (0, 5, 10, 15)
    assert parse_colon_key_token("C::13").stack == (0, 4, 7, 10, 14, 21)
    assert parse_colon_key_token("Gb:1:maj7/D").stack == (0, 4, 7, 11)


@pytest.mark.parametrize("token", ["C", "Am", "F#m", ""])
def test_a_token_without_a_colon_is_not_a_colon_token(token):
    assert parse_colon_key_token(token) is None


@pytest.mark.parametrize("bad, error, match", [
    (":::", TokenSyntaxError, "Too many"),
    ("C:1:maj:x", TokenSyntaxError, "Too many"),
    ("::", TokenSyntaxError, "Missing root"),
    (" :1:maj", TokenSyntaxError, "Missing root"),
    ("C:x:maj", TokenSyntaxError, "Bad inversion"),
    ("C::bogus", InvalidRecipeError, "Unknown chord recipe"),
    ("C::maj/", InvalidBassError, "Missing bass"),
    ("C::maj/H", InvalidBassError, "Bad slash bass"),
    ("H::maj", InvalidKeyError, "Bad key 'H'"),
])
def test_malformed_colon_tokens_raise(bad, error, match):
    with pytest.raises(error, match=match):
        parse_colon_key_token(bad)


def test_a_misspelled_recipe_suggests_the_nearest_on_the_command_line_too():
    with pytest.raises(InvalidRecipeError, match=r"'mni9' in token 'A::mni9'\. Did you mean 'min9'\?"):
        parse_colon_key_token("A::mni9")
    with pytest.raises(InvalidKeyError, match=r"Bad key 'Q': a root is a note from A to G"):
        key_roots("C, Q")


def test_colon_token_errors_are_value_errors():
    # Callers (the CLI, the web layer's error classifier) catch ValueError.
    for error in (TokenSyntaxError, InvalidRecipeError, InvalidBassError,
                  InvalidRepetitionError, EmptyTokenError, InvalidKeyError):
        assert issubclass(error, ValueError)


# --- repetition: token*N ---------------------------------------------------------

@pytest.mark.parametrize("token, expected", [
    ("C", ("C", 1)),
    ("C*1", ("C", 1)),
    ("Am*3", ("Am", 3)),
    ("C::maj7*4", ("C::maj7", 4)),
    ("C:1:maj/G*2", ("C:1:maj/G", 2)),
    (" G * 16 ", ("G", 16)),
])
def test_repetition_splits_the_token_from_its_count(token, expected):
    assert parse_repetition_token(token) == expected


@pytest.mark.parametrize("bad, error, match", [
    ("C*2*3", InvalidRepetitionError, "Bad repetition syntax"),
    ("C*", InvalidRepetitionError, "Bad repetition count"),
    ("C*x", InvalidRepetitionError, "Bad repetition count"),
    ("C*0", InvalidRepetitionError, "must be >= 1"),
    # the count check must not be swallowed by the int() parse's except clause
    ("C*-1", InvalidRepetitionError, "must be >= 1"),
    ("*4", EmptyTokenError, "Empty base"),
    (" *4", EmptyTokenError, "Empty base"),
])
def test_malformed_repetitions_raise(bad, error, match):
    with pytest.raises(error, match=match):
        parse_repetition_token(bad)


# --- chains: [a,b,...]*N ----------------------------------------------------------

@pytest.mark.parametrize("token, expected", [
    ("[C,G]*2", (["C", "G"], 2)),
    ("[C, F , G]*1", (["C", "F", "G"], 1)),
    ("[A:1:maj*2,B::min]*3", (["A:1:maj*2", "B::min"], 3)),  # members keep their own *N
    ("[C,,G]*2", (["C", "G"], 2)),                           # empty members are skipped
    ("[C,G*4", (["C", "G"], 4)),                             # the closing bracket is optional
])
def test_a_chain_is_its_members_and_a_count(token, expected):
    assert parse_chain_repetition(token) == expected


@pytest.mark.parametrize("bad, error, match", [
    ("A*3", InvalidRepetitionError, "must start with bracket"),
    ("[A,B]", InvalidRepetitionError, r"must have \*N count"),
    ("[A,B]*x", InvalidRepetitionError, r"must have \*N count"),
    ("[A,B]*0", InvalidRepetitionError, "must be >= 1"),
    ("[]*2", EmptyTokenError, "Empty chain"),
    ("[ , ]*2", EmptyTokenError, "Empty chain"),
])
def test_malformed_chains_raise(bad, error, match):
    with pytest.raises(error, match=match):
        parse_chain_repetition(bad)


# --- key_roots: expanding --keys --------------------------------------------------

@pytest.mark.parametrize("keys, expected", [
    ("C", ["C"]),
    ("C,F,G", ["C", "F", "G"]),
    (" C , ,F ", ["C", "F"]),                                  # blanks are skipped
    ("C,Am*3,G", ["C", "Am", "Am", "Am", "G"]),
    ("[C,G]*2,Am", ["C", "G", "C", "G", "Am"]),
    ("[C,G*2]*2", ["C", "G", "G", "C", "G", "G"]),             # repetition inside a chain
    ("[C,F]*2,[G,Am]*1,D*2", ["C", "F", "C", "F", "G", "Am", "D", "D"]),
    # colon tokens are validated and kept verbatim
    ("C::maj7,Bbm:1:min7", ["C::maj7", "Bbm:1:min7"]),
    ("[C::maj7,G::7]*2", ["C::maj7", "G::7", "C::maj7", "G::7"]),
])
def test_key_roots_expands_repetitions_and_chains(keys, expected):
    assert key_roots(keys) == expected


@pytest.mark.parametrize("keys, expected", [
    ("C#,D#,F#,G#,A#", ["Db", "Eb", "Gb", "Ab", "Bb"]),  # sharps to the project's flats
    ("Gm,F#m,Ebmin", ["Gm", "Gbm", "Ebm"]),              # minor stays minor, written m
    ("C♯,G♭", ["Db", "Gb"]),                             # unicode accidentals
    ("c,bb,f#", ["C", "Bb", "Gb"]),                      # any case
    ("GBm,Gbm,F#m", ["Gbm", "Gbm", "Gbm"]),              # an uppercase accidental too
    ("F#M,CM", ["Gb", "C"]),                             # M is no minor: the root alone
])
def test_key_roots_normalizes_bare_roots(keys, expected):
    # A bare root's chord comes from --chords; a minor one draws the minor chords.
    assert key_roots(keys) == expected


@pytest.mark.parametrize("keys, error, match", [
    ("C,Zz,G", InvalidKeyError, "Bad key 'Zz'"),
    ("C,H", InvalidKeyError, "Bad key"),
    ("C::bogus", InvalidRecipeError, "Unknown chord recipe"),
    ("C*0", InvalidRepetitionError, "must be >= 1"),
    # a chain's error keeps its type and names the chain
    ("[C,Zz]*2", InvalidKeyError, r"Invalid chain repetition '\[C,Zz\]\*2'.*Bad key"),
    ("[C,G]*0", InvalidRepetitionError, "Invalid chain repetition"),
    ("[C,G]", InvalidRepetitionError, "Invalid chain repetition"),
])
def test_key_roots_rejects_bad_keys(keys, error, match):
    with pytest.raises(error, match=match):
        key_roots(keys)


# --- a chord written as a lead sheet writes it -----------------------------------
# Not read (ADR-0001), but the error says how this notation writes it, and every
# spelling it gives plays.

@pytest.mark.parametrize("symbol, written", [
    ("Dm7", "D::min7"), ("G7", "G::7"), ("Cmaj7", "C::maj7"), ("C/E", "C::maj/E"),
    ("Am7/G", "A::min7/G"), ("Bbm7", "Bb::min7"), ("F#m7b5", "F#::m7b5"), ("CM7", "C::maj7"),
    ("C-7", "C::min7"), ("Cø", "C::hdim7"),
    ("Cø7", "C::hdim7"), ("C°7", "C::dim7"), ("Co", "C::dim"), ("C+", "C::aug"),
    ("C6", "C::majadd6"), ("Cm6", "C::minadd6"), ("Cadd9", "C::majadd9"), ("Cmadd9", "C::minadd9"),
    ("Csus", "C::sus4"), ("Csus2", "C::sus2"), ("C9", "C::9"), ("Cm9", "C::min9"),
    ("CmMaj7", "C::mmaj7"), ("C7#9", "C::7#9"), ("Ebmaj7", "Eb::maj7"), ("dm7", "D::min7"),
])
def test_a_chord_symbol_says_how_it_is_written(symbol, written):
    with pytest.raises(InvalidKeyError) as raised:
        key_roots(f"C, {symbol}")
    assert str(raised.value) == (
        f"Bad key '{symbol}': write it {written}, the root, two colons, then the chord's name.")
    key_roots(written)  # and it plays


def test_a_chord_symbol_keeps_its_repeat():
    with pytest.raises(InvalidKeyError, match=r"write it D::min7\*4,"):
        key_roots("Dm7*4")


@pytest.mark.parametrize("keys, error, said", [
    ("Dm7 G7 Cmaj7", InvalidKeyError,
     "'Dm7 G7 Cmaj7' is 3 chords: put a comma between them, D::min7, G::7, C::maj7."),
    ("C::maj7 F::maj7", TokenSyntaxError,
     "'C::maj7 F::maj7' is 2 chords: put a comma between them, C::maj7, F::maj7."),
    ("C::maj7*2 Dm7", InvalidRepetitionError,
     "'C::maj7*2 Dm7' is 2 chords: put a comma between them, C::maj7*2, D::min7."),
])
def test_chords_with_no_comma_between_say_to_put_one(keys, error, said):
    with pytest.raises(error) as raised:
        key_roots(keys)
    assert str(raised.value) == said


@pytest.mark.parametrize("keys", ["Gx", "H", "Zz", "C::maj7 Zz", "Q7"])
def test_what_is_no_chord_symbol_keeps_its_message(keys):
    with pytest.raises(ValueError) as raised:
        key_roots(keys)
    assert "write it" not in str(raised.value) and "put a comma" not in str(raised.value)


def test_spaces_inside_a_chord_still_play():
    # Spaces around a colon, a slash or a repeat have always been allowed.
    assert key_roots("C: :maj7, G::maj / C, A::min7 * 2") == ["C: :maj7", "G::maj / C", "A::min7", "A::min7"]


@pytest.mark.parametrize("keys", ["C*10000000", "[C,G]*6000"])
def test_a_chart_past_the_most_chords_a_piece_takes_is_an_error(keys):
    with pytest.raises(InvalidRepetitionError, match="9999 chords"):
        key_roots(keys)


@pytest.mark.parametrize("keys", [None, ""])
def test_without_keys_the_chart_is_the_circle_of_fifths(keys):
    assert key_roots(keys) == CIRCLE
