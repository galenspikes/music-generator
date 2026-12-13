# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The active drum map: letter → GM note number.

Owns loading a drum map from a percussion-library JSON
(``library/percussion_library.json`` by default, with a hardcoded GM
fallback) and the process-global *active* map that token parsing defaults
to. Depends only on :mod:`musicgen.errors` and :mod:`musicgen.paths`.
"""
import json
import threading
from pathlib import Path

from musicgen.errors import InvalidDrumLetterError, SpecError
from musicgen.paths import LIBRARY_DIR

__all__ = [
    "DEFAULT_PERC_LIB",
    "FALLBACK_DRUM_MAP",
    "read_library",
    "load_drum_map_from",
    "set_active_drum_map",
    "get_drum_map",
    "drum_note",
]

DEFAULT_PERC_LIB = LIBRARY_DIR / "percussion_library.json"

FALLBACK_DRUM_MAP = {
    # Kicks / snares
    "a": 35,  # Acoustic Bass Drum
    "b": 36,  # Bass Drum 1
    "c": 38,  # Acoustic Snare
    "d": 40,  # Electric Snare
    "e": 37,  # Side Stick / Rimshot
    "f": 39,  # Hand Clap

    # Hi-hats
    "g": 42,  # Closed Hi-Hat
    "h": 44,  # Pedal Hi-Hat
    "i": 46,  # Open Hi-Hat

    # Cymbals
    "j": 49,  # Crash Cymbal 1
    "k": 51,  # Ride Cymbal 1
    "l": 53,  # Ride Bell
    "m": 57,  # Crash Cymbal 2
    "n": 59,  # Ride Cymbal 2
    "o": 55,  # Splash Cymbal
    "p": 52,  # Chinese Cymbal

    # Toms
    "q": 41,  # Low Floor Tom
    "s": 45,  # Low Tom
    "t": 47,  # Low-Mid Tom
    "u": 48,  # Hi-Mid Tom
    "v": 50,  # High Tom

    # Percussion / toys
    "w": 54,  # Tambourine
    "x": 56,  # Cowbell
    "y": 69,  # Cabasa
    "z": 70,  # Maracas
}

# The process-global *active* drum map: a convenience default for the CLI
# and one-off scripts. Concurrent embedders (the web API) should prefer
# loading a map per request via load_drum_map_from() and passing it down
# explicitly (parse_pattern(..., drum_map=...), plan_percussion(...,
# drum_map=...)) instead of mutating this global.
_DRUM_MAP_CACHE: dict[str, int] | None = None
_DRUM_MAP_LOCK = threading.Lock()


def read_library(path: str | Path) -> dict:
    """What a percussion library file holds. One that can't be read, or isn't a
    library, is a :class:`errors.SpecError`."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise SpecError(
            f"Can't read the percussion library {path}: {exc.strerror}.") from exc
    except ValueError as exc:
        raise SpecError(f"The percussion library {path} isn't valid JSON: {exc}.") from exc
    if not isinstance(data, dict):
        raise SpecError(f"The percussion library {path} should hold a 'drum_map' and 'groups'.")
    return data


def load_drum_map_from(path: str | Path | None) -> dict[str, int]:
    """The drum letters of the percussion library at ``path``, over the standard
    ones. ``None`` is the bundled library, or just the standard letters if that
    one can't be read."""
    mapping = FALLBACK_DRUM_MAP.copy()
    try:
        data = read_library(path or DEFAULT_PERC_LIB)
    except SpecError:
        if path:
            raise
        return mapping

    payload = data.get("drum_map")
    if isinstance(payload, dict):
        parsed: dict[str, int] = {}
        for raw_key, raw_val in payload.items():
            key = str(raw_key).strip().lower()
            if not key:
                continue
            note_val = raw_val.get("note") if isinstance(raw_val, dict) else raw_val
            try:
                note_int = int(note_val)
            except (TypeError, ValueError):
                continue
            parsed[key] = note_int
        if parsed:
            mapping.update(parsed)
    return mapping


def set_active_drum_map(source: str | Path | None) -> dict[str, int]:
    mapping = load_drum_map_from(source)
    global _DRUM_MAP_CACHE
    with _DRUM_MAP_LOCK:
        _DRUM_MAP_CACHE = mapping
    return mapping


def get_drum_map() -> dict[str, int]:
    with _DRUM_MAP_LOCK:
        mapping = _DRUM_MAP_CACHE
    if mapping is None:
        return set_active_drum_map(None)
    return mapping


def drum_note(letter: str, drum_map: dict[str, int] | None = None) -> int:
    """The MIDI note of one drum letter (default: in the active map)."""
    mapping = drum_map or get_drum_map()
    if letter.strip().lower() not in mapping:
        raise InvalidDrumLetterError(f"Unknown drum letter '{letter}'")
    return mapping[letter.strip().lower()]
