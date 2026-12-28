# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Errors as the web API reports them: :class:`GenerationError`, a failure
with a machine-readable ``error_type``/``code`` and a human ``suggestion``,
and the :class:`ErrorClassifier` that turns engine exceptions into one.

The typed exceptions themselves live in :mod:`errors` (no imports, so every
layer can raise them); the suggestions live here because they need runtime
context such as the active drum map. Codes: docs/reference/error-codes.md.
"""

from __future__ import annotations

import re

from musicgen import errors
from musicgen.percussion.drum_map import get_drum_map


class GenerationError(RuntimeError):
    """A spec could not be turned into music (bad tokens, bad args, …).

    Carries optional structured fields so the web UI can show an *actionable*
    error — a machine-readable ``error_type``/``code`` and a human ``suggestion``
    ("Valid roots: C, Db, D, …") alongside the raw message. A bare
    ``GenerationError("msg")`` gets the generic classification;
    ``generator_api.generate`` reclassifies it from its message.
    """

    def __init__(self, message, *, error_type="generation_error",
                 suggestion="", code="ERR_GEN_000"):
        super().__init__(message)
        self.error_type = error_type
        self.suggestion = suggestion
        self.code = code

    def as_dict(self) -> dict:
        return {
            "error_type": self.error_type,
            "message": str(self),
            "suggestion": self.suggestion,
            "code": self.code,
        }


# Chord roots, in a friendly chromatic order (flats preferred), for
# "invalid chord" suggestions — the musically useful subset of NOTE_TO_PC,
# which also lists rarer spellings (B#, Fb, E#, Cb) we don't need to advertise.
_FRIENDLY_ROOTS = ["C", "Db", "D", "Eb", "E", "F",
                   "Gb", "G", "Ab", "A", "Bb", "B"]

# duration letter → what it means; the first letter of every rhythm token.
_DUR_CRIB = "w=whole, h=half, q=quarter, e=eighth, s=16th, t=32nd"


def _drum_letter_crib() -> str:
    """A short 'letter=name' crib drawn from the active drum map, for
    unknown-drum-letter suggestions. Falls back to the standard kit if the
    map can't be read."""
    common = [("b", "kick"), ("c", "snare"), ("g", "hi-hat"),
              ("i", "open-hat"), ("k", "ride"), ("j", "crash"),
              ("s", "tom"), ("f", "clap")]
    try:
        dm = get_drum_map() or {}
    except (OSError, ValueError, KeyError):
        # get_drum_map may lazily load the percussion library from disk:
        # a missing/unreadable file (OSError), malformed JSON (ValueError),
        # or a map missing expected entries (KeyError) all just mean we
        # can't tailor the crib — fall back to the standard-kit letters.
        dm = {}
    have = [f"{ltr}={name}" for ltr, name in common if not dm or ltr in dm]
    return ", ".join(have) if have else "b=kick, c=snare, g=hi-hat, k=ride"


class ErrorClassifier:
    """Turns engine failures into actionable ``(error_type, suggestion, code)``.

    Two strategies, in order of preference:

    - **typed dispatch**: :class:`errors.TokenSyntaxError` subclasses and
      :class:`errors.SpecError` carry ``error_type``/``code`` on the class; the suggestion registry here adds
      the human fix. Suggestions live in this layer (not on the exceptions)
      because they need runtime context — the active drum map, the friendly
      root list. Registry values are callables so the drum crib reflects the
      map active at classification time.
    - **message matching**: the fallback for errors that reach the boundary
      as bare strings (deep engine raises, ``SystemExit`` text). Pattern-
      matches the human strings the parsers historically raised. Unknown
      messages get a safe generic classification — never a crash.

    The error codes are documented in ``docs/reference/error-codes.md``.
    """

    def __init__(self) -> None:
        self._suggestions: dict[type, object] = {
            errors.InvalidKeyError: lambda: (
                "Chord roots are note names — try one of: "
                f"{', '.join(_FRIENDLY_ROOTS)} (optionally with a recipe, "
                "e.g. C::maj7)."),
            errors.InvalidRecipeError: lambda: (
                "That chord recipe isn't known. Browse Docs → Chord Recipes for "
                "valid names (e.g. maj7, min9, sus4, 13)."),
            errors.InvalidBassError: lambda: (
                "A slash chord needs a bass note after '/', e.g. C::maj7/G."),
            errors.InvalidDrumLetterError: lambda: (
                f"Valid drum letters: {_drum_letter_crib()} — see the drum "
                "legend under the pattern field for the full list."),
            errors.InvalidDurationError: lambda: (
                f"Each token starts with a duration letter ({_DUR_CRIB}), then "
                "the drum letters — e.g. qb = quarter kick, eg = eighth hi-hat."),
            errors.InvalidRepetitionError: lambda: (
                "Repeats use *N — e.g. C*4, or [C, G]*2 for a group."),
            errors.EmptyTokenError: lambda: (
                "A token came out empty — check for a stray comma or a ':' with "
                "nothing after it."),
            errors.TokenSyntaxError: lambda: (
                "Check the chord and percussion tokens against Docs → Token grammar."),
            errors.InvalidSongError: lambda: (
                "Fix the song's settings — see Docs → Song format."),
            errors.SpecError: lambda: (
                "Two settings contradict each other or one is malformed — the "
                "message names it."),
        }

    def classify_exception(self, exc: BaseException) -> tuple[str, str, str]:
        """Typed dispatch when possible; message matching otherwise. A new
        exception subclass without its own registry entry inherits the
        nearest ancestor's suggestion via the MRO walk. A song with one
        problem, a typo in its tokens, gets that token's hint."""
        if isinstance(exc, errors.InvalidSongError) and "\n" not in str(exc):
            typed = self.classify_message(str(exc))
            if typed[0] != "generation_error":
                return typed
        if isinstance(exc, (errors.TokenSyntaxError, errors.SpecError)):
            for klass in type(exc).__mro__:
                fn = self._suggestions.get(klass)
                if fn is not None:
                    return (exc.error_type, fn(), exc.code)
        return self.classify_message(str(exc))

    def classify_message(self, message: str) -> tuple[str, str, str]:
        """The string-matching fallback for bare error messages."""
        m = message or ""
        if re.search(r"[Bb]ad key '([^']*)'", m):
            return ("invalid_chord",
                    self._suggestions[errors.InvalidKeyError](),
                    "ERR_CHORD_001")
        if "has no tones" in m or "recipe" in m.lower():
            return ("invalid_recipe",
                    self._suggestions[errors.InvalidRecipeError](),
                    "ERR_CHORD_002")
        if re.search(r"[Mm]issing bass note", m):
            return ("invalid_chord",
                    self._suggestions[errors.InvalidBassError](),
                    "ERR_CHORD_003")
        if re.search(r"[Uu]nknown drum letter", m):
            return ("invalid_drum",
                    self._suggestions[errors.InvalidDrumLetterError](),
                    "ERR_PERC_001")
        if re.search(r"[Bb]ad duration|duration in token|[Ii]ncomplete token", m):
            return ("invalid_duration",
                    self._suggestions[errors.InvalidDurationError](),
                    "ERR_DUR_001")
        if re.search(r"repetition|\*N", m):
            return ("invalid_syntax",
                    self._suggestions[errors.InvalidRepetitionError](),
                    "ERR_SYNTAX_001")
        if re.search(r"[Ee]mpty .*token|[Ee]mpty chain|[Ee]mpty base", m):
            return ("invalid_syntax",
                    self._suggestions[errors.EmptyTokenError](),
                    "ERR_SYNTAX_002")
        if re.search(r"[Bb]ad (melody|chord interrupter) token", m):
            return ("invalid_syntax",
                    self._suggestions[errors.TokenSyntaxError](),
                    "ERR_SYNTAX_000")
        return ("generation_error",
                self._suggestions[errors.TokenSyntaxError](),
                "ERR_GEN_000")

    def classified(self, message: str) -> GenerationError:
        """Build a GenerationError with a suggestion inferred from its message."""
        error_type, suggestion, code = self.classify_message(message)
        return GenerationError(message, error_type=error_type,
                               suggestion=suggestion, code=code)

    def classified_exc(self, exc: BaseException) -> GenerationError:
        """Build a GenerationError classified from the exception itself."""
        error_type, suggestion, code = self.classify_exception(exc)
        return GenerationError(str(exc), error_type=error_type,
                               suggestion=suggestion, code=code)


_CLASSIFIER = ErrorClassifier()


# Module-level entry points over the shared classifier.

def classify_exception(exc: BaseException) -> tuple[str, str, str]:
    """Map an exception to ``(error_type, suggestion, code)``. See
    :class:`ErrorClassifier`."""
    return _CLASSIFIER.classify_exception(exc)


def classify_error(message: str) -> tuple[str, str, str]:
    """Map a raw engine error message to ``(error_type, suggestion, code)``.
    The string-matching fallback behind :func:`classify_exception`."""
    return _CLASSIFIER.classify_message(message)


def classified(message: str) -> GenerationError:
    """A GenerationError whose classification is inferred from its message."""
    return _CLASSIFIER.classified(message)


def classified_exc(exc: BaseException) -> GenerationError:
    """A GenerationError classified from the exception itself."""
    return _CLASSIFIER.classified_exc(exc)
