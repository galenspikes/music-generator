# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The song file format: every setting a song can make, and what it accepts.

:func:`check_song` holds a raw song document against the tables below and
raises one :class:`errors.InvalidSongError` naming everything wrong with it, so
a misspelled setting or value is an error instead of being ignored. The
defaults those settings fall back on are :data:`arrangement.BASE_DEFAULTS`;
the format is described for people in docs/reference/song-format.md.

It checks names, choices and ranges. The token strings inside (``keys``,
``melody``, drum patterns) are checked by their own parsers when they play.

A check is a function ``(value, where, problems)`` that appends a message for
each thing wrong; the functions starting with an underscore below build them.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from musicgen.composition import CHORD_FAMILIES, CHORD_ORDERS
from musicgen.errors import InvalidSongError, SpecError
from musicgen.feel import FEEL_PRESETS
from musicgen.instruments import resolve_instrument
from musicgen.lead import LEAD_REGISTERS
from musicgen.melody import SCALES
from musicgen.notes import DUR_MAP, VOICE_ORDER, parse_key_name
from musicgen.suggest import did_you_mean, not_one_of
from musicgen.voicing import BASS_STYLES, SATB_STYLES

__all__ = ["SONG", "DEFAULTS", "SECTION", "MIX_CONTROLS", "check_song"]

Check = Callable[[object, str, list[str]], None]

# A section's mix settings -> the MIDI control change each one sends.
MIX_CONTROLS = {"vol": 7, "pan": 10, "reverb": 91, "chorus": 93}


# --- checks for one value ----------------------------------------------------------

def _text(value, where, problems):
    if isinstance(value, (bool, dict, list)) or value is None:
        problems.append(f"{where} should be text, not {value!r}.")


def _flag(value, where, problems):
    if not isinstance(value, bool):
        problems.append(f"{where} should be true or false, not {value!r}.")


def _number(low: float | None = None, high: float | None = None, *,
            above: float | None = None) -> Check:
    """A number from ``low`` to ``high``, or greater than ``above``."""
    if above is not None:
        wanted = f"a number above {above:g}"
    elif high is not None:
        wanted = f"a number from {low:g} to {high:g}"
    else:
        wanted = f"a number, {low:g} or more"

    def check(value, where, problems):
        try:
            number = None if isinstance(value, bool) else float(value)
        except (TypeError, ValueError):
            number = None
        if (number is None or number != number  # NaN
                or (above is not None and number <= above)
                or (low is not None and number < low)
                or (high is not None and number > high)):
            problems.append(f"{where} should be {wanted}, not {value!r}.")
    return check


def _one_of(choices: Iterable[str], *, any_case: bool = False) -> Check:
    names = list(choices)

    def check(value, where, problems):
        name = value.strip().lower() if any_case and isinstance(value, str) else value
        if name not in names:
            problems.append(f"{where}: {not_one_of(value, names)}")
    return check


def _instrument(value, where, problems):
    _text(value, where, problems)
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        try:
            resolve_instrument(str(value))
        except SpecError as exc:
            problems.append(f"{where}: {exc}")


def _key(value, where, problems):
    try:
        parse_key_name(str(value))
    except ValueError as exc:
        problems.append(f"{where}: {exc}")


def _fill(value, where, problems):
    if isinstance(value, bool) or not re.fullmatch(
            r"(\d+(\.\d*)?|\.\d+)\s*(bars?)?", str(value).strip().lower()):
        problems.append(f"{where} should be a length in bars, like 1 or '2bars', not {value!r}.")


# --- checks that hold other checks ----------------------------------------------------

def _list_of(item: Check) -> Check:
    def check(value, where, problems):
        if not isinstance(value, list):
            problems.append(f"{where} should be a list, not {value!r}.")
            return
        for i, entry in enumerate(value):
            item(entry, f"{where} #{i + 1}", problems)
    return check


def _or_none(inner: Check) -> Check:
    """``inner``, or left empty (``null``) for none."""
    def check(value, where, problems):
        if value is not None:
            inner(value, where, problems)
    return check


def _or_blank(inner: Check) -> Check:
    """``inner``, or switched off with ``null``, ``false`` or ``""``."""
    def check(value, where, problems):
        if not (value is None or value is False or value == ""):
            inner(value, where, problems)
    return check


def _group(settings: dict[str, Check]) -> Check:
    def check(value, where, problems):
        if not isinstance(value, dict):
            problems.append(f"{where} should hold settings ({', '.join(settings)}), "
                            f"not {value!r}.")
            return
        _check_settings(value, settings, f"{where}.", problems)
    return check


def _pocket(value, where, problems):
    if isinstance(value, dict):  # letters are checked against the drum map at render time
        for letter, delay in value.items():
            _number(0.0)(delay, f"{where}.{letter}", problems)
    else:
        _text(value, where, problems)  # the CLI's spelling: "c:0.03,d:0.02"


# --- the format ----------------------------------------------------------------------

_share = _number(0.0, 1.0)
_midi_value = _number(0, 127)

# What a section (or a block, or one form entry's overrides) can set.
SECTION: dict[str, Check] = {
    "name": _text,
    "keys": _or_none(_text),  # build_spec says which section is missing its chords
    "bars": _or_none(_number(above=0)),
    "repeat": _or_none(_number(above=0)),
    "tempo": _number(above=0),
    "chord_length": _one_of(DUR_MAP),
    "instrument": _instrument,
    "voices": _or_none(_group(dict.fromkeys(VOICE_ORDER, _instrument))),
    "satb": _one_of(SATB_STYLES),
    "counterpoint": _group({
        "step": _number(above=0), "suspension_prob": _share, "anticipation_prob": _share}),
    "bass": _group({
        "style": _one_of(BASS_STYLES), "step": _number(above=0), "lock_kick": _flag}),
    "chords": _list_of(_one_of(CHORD_FAMILIES)),
    "chords_order": _one_of(CHORD_ORDERS),
    "perc": _or_none(_group({
        "main": _or_blank(_text), "interrupters": _or_none(_list_of(_text)),
        "fill_rate": _share, "ghost_rate": _share, "ghost_note": _text,
        "pocket": _or_blank(_pocket)})),
    "feel": _or_blank(_one_of(FEEL_PRESETS, any_case=True)),
    "key": _or_blank(_key),
    "mode": _or_blank(_one_of(SCALES, any_case=True)),
    "melody": _or_blank(_text),
    "melody_relative": _one_of(("key", "chord")),
    "lead": _or_blank(_group({
        "instrument": _instrument, "motif": _or_blank(_text), "density": _share,
        "rests": _share, "register": _one_of(LEAD_REGISTERS, any_case=True)})),
    "dynamics": _or_none(_group({"intensity": _number(0.0)})),
    "mix": _or_none(_group(dict.fromkeys(
        (*VOICE_ORDER, "lead", "drums"), _group(dict.fromkeys(MIX_CONTROLS, _midi_value))))),
    "transition": _or_none(_group({"fill": _or_blank(_fill), "crash": _or_none(_flag)})),
}

# These apply to the whole song, so only its ``defaults`` can set them.
SONG_WIDE: dict[str, Check] = {"swing": _number(0.0, 0.75), "pan_spread": _share}

DEFAULTS: dict[str, Check] = {**SECTION, **SONG_WIDE}


def _sections(value, where, problems):
    if isinstance(value, list):
        for i, section in enumerate(value):
            if isinstance(section, dict):  # build_spec reports one that isn't
                name = section.get("name")
                _check_settings(section, SECTION,
                                f"Section {name!r}: " if name else f"Section {i + 1}: ", problems)


def _blocks(value, where, problems):
    if isinstance(value, dict):
        for name, block in value.items():
            if isinstance(block, dict):
                _check_settings(block, SECTION, f"Block {name!r}: ", problems)
            else:
                problems.append(f"Block {name!r} should hold a section's settings, not {block!r}.")


def _form(value, where, problems):
    if isinstance(value, list):
        for i, entry in enumerate(value):
            if isinstance(entry, dict):  # {block: overrides}; _expand_form checks the shape
                for name, overrides in entry.items():
                    if isinstance(overrides, dict):
                        _check_settings(overrides, SECTION,
                                        f"Form entry {i + 1} ({name}): ", problems)


def _defaults(value, where, problems):
    if isinstance(value, dict):
        _check_settings(value, DEFAULTS, "defaults.", problems)
    else:
        problems.append(f"defaults should hold settings, not {value!r}.")


# The top level of a song file.
SONG: dict[str, Check] = {
    "title": _or_none(_text),
    "description": _or_none(_text),
    "tempo": _number(above=0),
    "soundfont": _or_none(_text),
    "length": _or_none(_group({"seconds": _number(above=0)})),
    "defaults": _or_none(_defaults),
    "sections": _sections,
    "blocks": _blocks,
    "form": _form,
}


def _check_settings(values: dict, settings: dict[str, Check], prefix: str,
                    problems: list[str]) -> None:
    """Check each of ``values`` with the setting it names; ``prefix`` says
    where they are in the song."""
    for name, value in values.items():
        check = settings.get(name)
        if check:
            check(value, f"{prefix}{name}", problems)
        elif settings is SONG and name in DEFAULTS:
            problems.append(f"'{name}' goes under 'defaults' (or in a section).")
        elif settings is SECTION and name in SONG_WIDE:
            problems.append(f"{prefix}{name} is set for the whole song: put it under 'defaults'.")
        else:
            problems.append(f"{prefix}{name} isn't a setting.{did_you_mean(name, settings)}"
                            f" Settings here: {', '.join(settings)}.")


def check_song(song: object) -> None:
    """Raise :class:`errors.InvalidSongError` listing, one per line, every
    setting in ``song`` (a parsed song file) that doesn't exist or has a value
    it can't take.

    >>> check_song({"sections": [{"name": "A", "keys": "C", "bass": {"style": "wlaking"}}]})
    Traceback (most recent call last):
    ...
    musicgen.errors.InvalidSongError: Section 'A': bass.style: 'wlaking' isn't one of \
follow, none, root, octaves, fifths, walking, arp. Did you mean 'walking'?
    """
    if not isinstance(song, dict):
        raise InvalidSongError("Song file must be a mapping at the top level.")
    problems: list[str] = []
    _check_settings(song, SONG, "", problems)
    if problems:
        raise InvalidSongError("\n".join(problems))
