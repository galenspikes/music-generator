# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The operators every notation shares (ADR-0004), in one expander:

- ``token*N`` plays a token N times;
- ``[a b c]*N`` plays a group N times (a group alone, ``[a b c]``, plays once);
- ``[a b c]=d`` fits a group to the duration ``d``: its tokens keep their proportions
  and together last exactly ``d``. A tuplet: ``[e5 e3 e1]=q`` is three eighths in a
  quarter. Then ``*N`` may follow: ``[e1 e2 e3]=q*4``.

Groups nest, and a token inside one keeps its own ``*N``. Chord charts, chord rhythms,
drum patterns and melodies all expand through :func:`expand`; each says, as a
:class:`Language`, how its tokens are separated, how to read one and, if it has
durations, how long one lasts. A chord chart has none, so ``=`` there is an error.

A fitted group's lengths are worked out as fractions, from the start of the whole
pattern: each token lasts the difference between where it starts and where it ends, so
adding them up from the pattern's start lands exactly where the group ends. A token
from a fitted group is marked (``fit``), and swing leaves it where it is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Generic, TypeVar

from musicgen.errors import (
    EmptyTokenError, InvalidDurationError, InvalidRepetitionError, TokenSyntaxError)

__all__ = ["Language", "expand"]

T = TypeVar("T")


@dataclass(frozen=True)
class Language(Generic[T]):
    """How one notation's tokens are written, for :func:`expand`."""
    name: str                                   # "chord chart", "melody", ... in errors
    read: Callable[[str], T]                    # one token, as the notation reads it
    sep: str | None = ","                       # what separates tokens; None: spaces
    # The notation's lengths, for ``=d``: d's letters (``w`` to ``t``) and their beats,
    # and whether d can be dotted. None: it has no durations, and ``=`` is an error.
    lengths: dict[str, float] | None = None
    dotted: bool = False
    length: Callable[[T], float] | None = None  # how long a token lasts, in beats
    fit: Callable[[T, float], T] | None = None  # the token lasting this long, in a group
    modifiers: bool = False                     # a token's own [..] after its first letter
    most: int | None = None                     # the most tokens it expands to
    too_many: str = ""                          # the error past ``most``: {token}, {most}
    # What to say instead when a token, *N and all, can't be read: None keeps the error.
    explain: Callable[[str], str | None] | None = None


@dataclass(frozen=True)
class _Atom:
    text: str          # the token without its *N
    times: int
    written: str       # as written, for errors


@dataclass(frozen=True)
class _Group:
    items: tuple
    fit: Fraction | None
    times: int
    written: str


def expand(text: str, language: Language[T]) -> list[T]:
    """``text``'s tokens, read by ``language``, with every ``*N`` played out and every
    fitted group fitted. Errors name the token and say what was expected."""
    items = _Parser(text or "", language).parse()
    read_once: dict[str, T] = {}
    out: list[tuple[T, Fraction | None, bool]] = []
    _play(items, Fraction(1), False, language, read_once, out)
    if not any(fitted for _, _, fitted in out):
        return [token for token, _, _ in out]
    # From the pattern's start: each fitted token lasts from where it starts to where
    # it ends, as floats, so they add up to exactly where its group ends.
    played, at, before = [], Fraction(0), 0.0
    for token, beats, fitted in out:
        at += beats
        if fitted:
            token = language.fit(token, float(at) - before)
        played.append(token)
        before = float(at)
    return played


def _play(items, scale: Fraction, fitted: bool, language: Language, read_once: dict,
          out: list) -> None:
    for item in items:
        if isinstance(item, _Atom):
            if item.text not in read_once:
                read_once[item.text] = _read(item, language)
            token = read_once[item.text]
            if language.most is not None and len(out) + item.times > language.most:
                raise InvalidRepetitionError(
                    language.too_many.format(token=item.written, most=language.most))
            beats = Fraction(language.length(token)) * scale if language.length else None
            out.extend([(token, beats, fitted)] * item.times)
            continue
        inner = scale
        if item.fit is not None:
            whole = _beats(item.items, language, read_once)
            if whole <= 0:
                raise EmptyTokenError(f"The group '{item.written}' lasts no time, so it "
                                      "can't be fitted to a length.")
            inner = scale * item.fit / whole
        for _ in range(item.times):
            _play(item.items, inner, fitted or item.fit is not None, language, read_once, out)


def _read(atom: _Atom, language: Language):
    try:
        return language.read(atom.text)
    except ValueError as exc:
        raise _explained(exc, atom.written, language) from exc


def _explained(exc: ValueError, written: str, language: Language) -> ValueError:
    said = language.explain(written) if language.explain else None
    return type(exc)(said) if said else exc


def _beats(items, language: Language, read_once: dict) -> Fraction:
    """How long ``items`` last as written, before any fitting of their own group."""
    total = Fraction(0)
    for item in items:
        if isinstance(item, _Atom):
            if item.text not in read_once:
                read_once[item.text] = _read(item, language)
            total += Fraction(language.length(read_once[item.text])) * item.times
        elif item.fit is not None:
            total += item.fit * item.times
        else:
            total += _beats(item.items, language, read_once) * item.times
    return total


class _Parser:
    """Reads ``text`` into atoms and groups, each with its operators."""

    def __init__(self, text: str, language: Language):
        self.text, self.lang, self.i = text, language, 0

    def parse(self) -> list:
        return self._sequence(closing=None)

    # --- where tokens begin and end ---------------------------------------------------

    def _is_sep(self, ch: str) -> bool:
        return ch.isspace() if self.lang.sep is None else ch == self.lang.sep

    def _skip(self) -> None:
        while self.i < len(self.text) and (self.text[self.i].isspace()
                                           or self._is_sep(self.text[self.i])):
            self.i += 1

    def _ends_token(self, ch: str) -> bool:
        return self._is_sep(ch) or ch == "]"

    def _sequence(self, closing: int | None) -> list:
        items: list = []
        while True:
            self._skip()
            if self.i >= len(self.text):
                if closing is not None:
                    raise TokenSyntaxError(
                        f"The group opened at '{self.text[closing:].strip()}' has no ']' "
                        f"to close it, in the {self.lang.name} '{self.text.strip()}'.")
                return items
            ch = self.text[self.i]
            if ch == "]":
                if closing is None:
                    raise TokenSyntaxError(
                        f"A ']' with no '[' before it, in the {self.lang.name} "
                        f"'{self.text.strip()}'.")
                self.i += 1
                return items
            items.append(self._group() if ch == "[" else self._atom())

    # --- a group and its operators ------------------------------------------------------

    def _group(self) -> _Group:
        start = self.i
        self.i += 1
        items = self._sequence(closing=start)
        if not items:
            raise EmptyTokenError(
                f"Empty group in '{self._written(start)}': a group needs a token in it.")
        fit = None
        if self._next("="):
            fit = self._duration(start)
        times = self._times(start) if self._next("*") else 1
        written = self._written(start)
        if self.i < len(self.text) and not self._ends_token(self.text[self.i]):
            raise TokenSyntaxError(
                f"'{written}{self._rest()}': after a group comes =length or *N, then "
                f"{'a space' if self.lang.sep is None else repr(self.lang.sep)}.")
        return _Group(tuple(items), fit, times, written)

    def _next(self, ch: str) -> bool:
        if self.i < len(self.text) and self.text[self.i] == ch:
            self.i += 1
            return True
        return False

    def _word(self) -> str:
        """What follows, up to the next token, ``*`` or ``]``."""
        start = self.i
        while self.i < len(self.text) and self.text[self.i] not in "*]" \
                and not self._is_sep(self.text[self.i]):
            self.i += 1
        return self.text[start:self.i].strip()

    def _duration(self, start: int) -> Fraction:
        word = self._word()
        if self.lang.lengths is None:
            raise TokenSyntaxError(
                f"'{self._written(start)}': a {self.lang.name} has no durations, so a "
                "group can't be fitted to one with =.")
        dot = self.lang.dotted and word.endswith(".")
        letter = word[:-1] if dot else word
        if letter not in self.lang.lengths:
            dotted = ", dotted or not" if self.lang.dotted else ""
            raise InvalidDurationError(
                f"'{self._written(start)}': the length after = is one of "
                f"{' '.join(self.lang.lengths)}{dotted}, like =q.")
        return Fraction(self.lang.lengths[letter]) * (Fraction(3, 2) if dot else 1)

    def _times(self, start: int) -> int:
        return _count(self._word(), self._written(start))

    def _written(self, start: int) -> str:
        return self.text[start:self.i].strip()

    def _rest(self) -> str:
        end = self.i
        while end < len(self.text) and not self._ends_token(self.text[end]):
            end += 1
        return self.text[self.i:end]

    # --- a token and its *N -------------------------------------------------------------

    def _atom(self) -> _Atom:
        start = self.i
        while self.i < len(self.text) and not self._ends_token(self.text[self.i]):
            if self.lang.modifiers and self.text[self.i] == "[" and self.i > start:
                close = self.text.find("]", self.i)
                self.i = len(self.text) if close < 0 else close + 1  # its reader says if unclosed
                continue
            if self.text[self.i] == "[":
                break
            self.i += 1
        written = self.text[start:self.i].strip()
        bare = _without_modifiers(written) if self.lang.modifiers else written
        if "=" in bare:
            if self.lang.lengths is None:
                raise TokenSyntaxError(
                    f"'{written}': a {self.lang.name} has no durations, so there's no = in it.")
            raise TokenSyntaxError(
                f"'{written}': = fits a group to a length, so it follows a group in "
                "brackets, like [e1 e2 e3]=q.")
        if "*" not in bare:
            return _Atom(written, 1, written)
        try:
            parts = written.split("*")
            if len(parts) != 2:
                raise InvalidRepetitionError(
                    f"Bad repetition syntax in '{written}' (use *N format)")
            base = parts[0].strip()
            if not base:
                raise EmptyTokenError(f"Empty base token in '{written}'")
            return _Atom(base, _count(parts[1].strip(), written), written)
        except ValueError as exc:
            raise _explained(exc, written, self.lang) from exc


def _count(word: str, written: str) -> int:
    try:
        count = int(word)
    except ValueError as exc:
        raise InvalidRepetitionError(f"Bad repetition count '{word}' in '{written}'") from exc
    if count < 1:
        raise InvalidRepetitionError(f"Repetition count must be >= 1, got {count}")
    return count


def _without_modifiers(token: str) -> str:
    """A drum token without its ``[vel+5,prob0.5]`` blocks, which can hold ``=``."""
    out, depth = [], 0
    for ch in token:
        depth += ch == "["
        if not depth:
            out.append(ch)
        depth -= ch == "]" and depth > 0
    return "".join(out)
