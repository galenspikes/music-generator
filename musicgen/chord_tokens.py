"""Chord token DSL: colon chords, repetition, and key expansion.

Parses the chord mini-language — ``root[:inv][:recipe][/bass]`` colon tokens — and
expands a comma-separated key string, its ``*N`` and ``[a,b,...]*N`` played out by the
shared expander (:mod:`musicgen.operators`), into a flat list of normalized key tokens
via :func:`key_roots`. Depends on :mod:`musicgen.notes` and :mod:`musicgen.recipes`.
See ``docs/reference/token-grammar.md``.
"""
import re

from musicgen.errors import (
    EmptyTokenError, InvalidBassError, InvalidKeyError, InvalidRecipeError, TokenSyntaxError)
from musicgen.notes import ChordDef, NOTE_TO_PC, ROOT_HELP, parse_key_name
from musicgen.operators import Language, expand
from musicgen.recipes import chord_recipe_names, get_chord_recipe
from musicgen.suggest import did_you_mean

__all__ = [
    "parse_colon_key_token",
    "CIRCLE_OF_FIFTHS",
    "key_roots",
]


def parse_colon_key_token(token: str) -> ChordDef | None:
    """Parse root[:inv][:recipe][/bass] tokens into a chord definition.

    The optional ``/bass`` suffix sets an explicit bass pitch class (a slash
    chord / pedal), e.g. ``G::maj/C`` is a G major triad voiced over C. The
    bass note need not be a chord tone, so pedals like ``E/A`` are supported.
    An explicit ``/bass`` overrides any inversion-derived bass.
    """

    if ":" not in token:
        return None

    raw = token.strip()
    if not raw:
        raise EmptyTokenError("Empty colon chord token")

    # Optional slash-bass suffix.
    slash_bass_pc: int | None = None
    if "/" in raw:
        raw, bass_part = raw.rsplit("/", 1)
        raw = raw.strip()
        bass_part = bass_part.strip()
        if not bass_part:
            raise InvalidBassError(f"Missing bass note after '/' in token '{token}'")
        try:
            slash_bass_pc, _ = parse_key_name(bass_part)
        except Exception as exc:
            raise InvalidBassError(
                f"Bad slash bass '{bass_part}' in token '{token}'") from exc

    parts = raw.split(":")
    if len(parts) > 3:
        raise TokenSyntaxError(f"Too many ':' sections in '{token}'")

    # pad to [root, inversion?, recipe?]
    while len(parts) < 3:
        parts.append("")

    root_part, inv_part, recipe_part = (p.strip() for p in parts[:3])
    if not root_part:
        raise TokenSyntaxError(f"Missing root in colon token '{token}'")

    root_pc, is_minor = parse_key_name(root_part)

    inversion: int | None = None
    if inv_part:
        try:
            inversion = int(inv_part)
        except ValueError as exc:
            raise TokenSyntaxError(
                f"Bad inversion '{inv_part}' in colon token '{token}'") from exc

    recipe_name = recipe_part or ("min" if is_minor else "maj")
    recipe = get_chord_recipe(recipe_name)
    if recipe is None:
        raise InvalidRecipeError(
            f"Unknown chord recipe '{recipe_name}' in token '{token}'."
            f"{did_you_mean(recipe_name, chord_recipe_names())}")

    if not recipe:
        raise InvalidRecipeError(f"Chord recipe '{recipe_name}' has no tones")

    pcs = tuple(sorted({(root_pc + off) % 12 for off in recipe}))
    bass_pc = None
    if inversion is not None:
        idx = inversion % len(recipe)
        bass_pc = (root_pc + recipe[idx]) % 12
    if slash_bass_pc is not None:
        bass_pc = slash_bass_pc  # explicit slash bass overrides inversion

    return ChordDef(root_pc=root_pc, pcs=pcs, bass_pc=bass_pc, label=token.strip(),
                    stack=tuple(sorted(set(recipe))))


_KEY_SHARP_TO_FLAT = {"C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb"}


def _normalize_key_token(base_token: str) -> str:
    """Validate one key token and return its canonical form.

    Colon tokens (e.g. ``C::maj7``) are validated and returned as-is. Bare roots
    are unicode-normalized and sharps folded to the project's flat spelling; a
    minor one (``m`` or ``min``) is written with ``m``, so the chord families draw
    its minor chords. ``M`` is no minor marker: ``F#M`` is the root alone. Raises
    ValueError on an unknown key.
    """
    if ":" in base_token:
        parse_colon_key_token(base_token)  # validate early; keep original token
        return base_token
    t = base_token.replace("♭", "b").replace("♯", "#")
    low = t.lower()
    minor = low.endswith("min") or t.endswith("m")
    if low.endswith("min"):
        t = t[:-3]
    elif low.endswith("m"):
        t = t[:-1]
    # Lowercase the accidental too, so "GBm"/"F#M" normalize the same as
    # "Gbm"/"F#m" instead of failing NOTE_TO_PC lookup on a stray uppercase B.
    t = (t[0].upper() + t[1:].lower()) if t else t
    t = _KEY_SHARP_TO_FLAT.get(t, t)
    if t not in NOTE_TO_PC:
        raise InvalidKeyError(f"Bad key '{base_token}': {ROOT_HELP}")
    return t + "m" if minor else t


# A chord as lead sheets write it: a root, the chord's mark, and a bass after a slash.
# Not read (ADR-0001); an error says how this notation writes it.
_CHORD_SYMBOL = re.compile(r"([A-Ga-g][b#♭♯]?)([^/\s:]*)(?:/([A-Ga-g][b#♭♯]?))?")
_WHOLE_MARKS = {"ø": "hdim7", "sus": "sus4"}
_SIGNS = (("-", "min"), ("ø", "hdim"), ("°", "dim"), ("o", "dim"), ("+", "aug"))


def _recipe_for(mark: str) -> str | None:
    """The recipe a lead sheet's mark means (m7, M7, -7, ø, °7, +, 6, add9…), if any."""
    word = _WHOLE_MARKS.get(mark, mark)
    for sign, name in _SIGNS:
        if word.startswith(sign):
            word = name + word[len(sign):]
    if word[:1] == "M" and not word.lower().startswith("maj"):
        word = "maj" + word[1:]
    elif word[:1] == "m" and not word.startswith(("maj", "min", "mmaj", "m7b5")):
        word = "min" + word[1:]
    for name in (mark, word, "maj" + word, "majadd" + word, word.replace("min", "minadd", 1)):
        if get_chord_recipe(name) is not None:
            return name.lower()
    return None


def _note(name: str) -> str:
    """``bb`` or ``B♭`` as the notation spells it: ``Bb``."""
    return name[0].upper() + name[1:].replace("♭", "b").replace("♯", "#")


def _written_here(symbol: str) -> str | None:
    """``Dm7`` as this notation writes it (``D::min7``), or None if it isn't a chord symbol."""
    found = _CHORD_SYMBOL.fullmatch(symbol)
    recipe = found and (_recipe_for(found[2]) if found[2] else "maj")
    if not recipe:
        return None
    token = f"{_note(found[1])}::{recipe}" + (f"/{_note(found[3])}" if found[3] else "")
    try:
        parse_colon_key_token(token)
    except ValueError:
        return None
    return token


def _spelled(part: str) -> str | None:
    """One chord, ``*N`` and all, as this notation writes it, or None if it can't tell."""
    base, _, count = part.partition("*")
    if not base or "*" in count or (count and not count.strip().isdigit()):
        return None
    try:
        _normalize_key_token(base)
        written = base
    except ValueError:
        written = _written_here(base)
    return written and written + (f"*{count}" if "*" in part else "")


def _how_to_write(tok: str) -> str | None:
    """What to say of a token that failed when it's chords as a lead sheet writes them, or
    several with no comma between: how to write them here."""
    parts = tok.split()
    spelled = [_spelled(part) for part in parts]
    if not parts or None in spelled:
        return None
    if len(parts) > 1:
        return f"'{tok}' is {len(parts)} chords: put a comma between them, {', '.join(spelled)}."
    if spelled[0] == tok:
        return None  # it plays as it is: something else failed
    return f"Bad key '{tok}': write it {spelled[0]}, the root, two colons, then the chord's name."


CIRCLE_OF_FIFTHS = ("C", "G", "D", "A", "E", "B", "Gb", "Db", "Ab", "Eb", "Bb", "F")


# The most chords one chart takes. A longer one is an error, not an allocation.
MAX_CHORDS = 9999


CHART: Language[str] = Language(
    "chord chart", _normalize_key_token, most=MAX_CHORDS, explain=_how_to_write,
    too_many=f"'{{token}}' takes a chart past {MAX_CHORDS} chords, the most one can have.")


def key_roots(keys_csv: str | None) -> list[str]:
    """Expand a ``--keys`` chart into one token per chord, ``*N`` and groups played out
    (:mod:`musicgen.operators`) and bare roots normalized. No chart at all is the circle
    of fifths."""
    if not keys_csv:
        return list(CIRCLE_OF_FIFTHS)
    return expand(keys_csv, CHART)
