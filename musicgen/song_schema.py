# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The song file format: every setting a song can make, and what it accepts.

The settings a song shares with the CLI and the web rack come from
:data:`settings.SETTINGS` (those with a ``song`` place): their names, limits and
defaults, and the way between the two spellings (:func:`to_song`,
:func:`from_song`). The ones only songs have are listed here.

:func:`check_song` holds a raw song document against that format. A misspelled
setting or value raises one :class:`errors.InvalidSongError` naming everything
wrong with it. A number past its limit is not an error: it moves to the nearest
one, with a warning. The format is described for people in
docs/reference/song-format.md.

It checks names, choices and ranges, and reads the token strings inside
(``keys``, ``melody``, drum patterns) with their own parsers, so a typo in one is
reported with where it is.

A check is a function ``(value, where, report)`` that returns the value to use
and notes in ``report`` each thing wrong or changed; the functions starting with
an underscore below build them.
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from musicgen.chord_tokens import key_roots
from musicgen.errors import InvalidSongError, SpecError
from musicgen.feel import FEEL_PRESETS
from musicgen.form import MAX_WALK, RULES
from musicgen.instruments import resolve_instrument
from musicgen.lead import LEAD_REGISTERS
from musicgen.melody import SCALES, parse_melody
from musicgen.notes import (
    DUR_MAP, LAYER_CHANNELS, MIX_CONTROLS, MIX_PARTS, VOICE_ORDER, parse_key_name)
from musicgen.percussion.drum_map import drum_note, load_drum_map_from
from musicgen.percussion.timeline import library_grooves, plan_percussion
from musicgen.percussion.tokens import parse_chord_interrupters, parse_pattern, parse_pocket_spec
from musicgen.process import KINDS, MATERIALS
from musicgen.ramp import ends, is_fraction, is_path, number
from musicgen.settings import (
    PROGRAM, SETTINGS, Choice, Flag, ListOf, Number, NumberOrPath, Setting, Text, clamp, clamp_text, mix_entries, mix_of,
    out_of_range)
from musicgen.suggest import did_you_mean, not_one_of

__all__ = ["SONG", "DEFAULTS", "SECTION", "LAYER", "LAYER_STEP", "MOVING", "check_song",
           "NONE_BY_DEFAULT", "to_song", "from_song"]


@dataclass
class Report:
    """What :func:`check_song` found: errors, and numbers it had to move.
    ``library`` is the percussion library its grooves are looked up in."""
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    library: str | None = None
    _drum_map: dict[str, int] | None = field(default=None, repr=False)

    def drum_map(self) -> dict[str, int]:
        """The drum letters the song plays with: its library's."""
        if self._drum_map is None:
            self._drum_map = load_drum_map_from(self.library)
        return self._drum_map


Check = Callable[[object, str, Report], object]

# Text settings that are ``None``, not empty text, when a song has none.
NONE_BY_DEFAULT = ("perc_pocket", "perc_main_key")


# --- the shared settings, in a song's terms ------------------------------------------

def _put(song: dict, place: str, value) -> None:
    """Set ``place`` (``bass.style``) in ``song``, making the group it's in."""
    *groups, name = place.split(".")
    for group in groups:
        song = song.setdefault(group, {})
    song[name] = value


def to_song(values: dict) -> dict:
    """``values``, ``{setting name: value}``, as a song file states them.

    >>> to_song({"bpm": 90, "bass_style": "root", "voice_instrument": ["bass=organ"]})
    {'voices': {'bass': 'organ'}, 'bass': {'style': 'root'}, 'tempo': 90}
    """
    song: dict = {}
    for setting in SETTINGS:
        if setting.song is None or setting.name not in values:
            continue
        value = values[setting.name]
        if setting.name == "voice_instrument":  # VOICE=NAME, ... -> {VOICE: NAME}
            pairs = (str(v).split("=", 1) for v in value or [] if "=" in str(v))
            value = {voice.strip(): name.strip() for voice, name in pairs}
        elif setting.name == "mix":  # PART.SEND=VALUE, ... -> {PART: {SEND: VALUE}}
            value = mix_of(value)[0]
        elif setting.name == "perc_pocket":
            value = value or ""  # states "none", so it replaces the one underneath
        _put(song, setting.song, value)
    return song


def from_song(defaults: dict) -> dict:
    """The reverse of :func:`to_song`: what a song's resolved defaults
    (:func:`musicgen.arrangement.resolve_defaults`) make every shared setting,
    ``{setting name: value}``."""
    return {s.name: _from_song(s, defaults) for s in SETTINGS if s.song}


def _from_song(setting: Setting, defaults: dict):
    value: object = defaults
    for name in setting.song.split("."):
        value = value.get(name) if isinstance(value, dict) else None
    if setting.name == "voice_instrument":
        return [f"{voice}={name}" for voice, name in (value or {}).items()]
    if setting.name == "mix":
        return mix_entries(value)
    if setting.name == "perc_pocket":
        if isinstance(value, dict):
            value = ",".join(f"{letter}:{beats}" for letter, beats in value.items())
    if setting.name in NONE_BY_DEFAULT:
        return value or None
    if value is None:
        value = setting.default
    match setting.kind:
        case Flag():
            return bool(value)
        case Number(whole=whole):
            return int(value) if whole else float(value)
        case NumberOrPath():
            return value if is_path(value) else float(value)
        case ListOf():
            return list(value or [])
    return "" if value is None else str(value)


# --- checks for one value ----------------------------------------------------------

def _text(value, where, report):
    if not isinstance(value, str):
        # YAML reads a bare 5, or 1:30, as a number
        quote = ": put it in quotes" if isinstance(value, (int, float)) else ""
        report.problems.append(f"{where} should be text, not {value!r}{quote}.")
    return value


def _label(value, where, report):
    """Text nothing reads but people, so a number will do (``title: 1999``)."""
    plain_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if plain_number else _text(value, where, report)


def _text_within(limits: Number) -> Check:
    """Text with numbers in it, each moved inside ``limits`` if it is past one."""
    def check(value, where, report):
        if not isinstance(value, str):
            return _text(value, where, report)
        value, moved = clamp_text(limits, value, where)
        report.warnings += moved
        return value
    return check


def _flag(value, where, report):
    if not isinstance(value, bool):
        report.problems.append(f"{where} should be true or false, not {value!r}.")
    return value


def _number(low: float | None = None, high: float | None = None) -> Check:
    """A number, moved to ``low`` or ``high`` if it is past it."""
    kind = Number(low, high)

    def check(value, where, report):
        try:
            number = math.nan if isinstance(value, bool) else float(value)
        except (TypeError, ValueError):
            number = math.nan
        used = clamp(kind, number)
        if isinstance(value, str) and ":" in value:
            report.problems.append(f"{where} can't move. A path ('start:end') works on "
                                   f"{', '.join(MOVING)}, in a section.")
        elif not math.isfinite(used):  # not a number, or infinite with no limit to stop at
            report.problems.append(f"{where} should be a number, not {value!r}.")
        elif used != number:
            report.warnings.append(out_of_range(where, number, used))
            return used
        elif isinstance(value, str):  # "96", quoted in the file
            return int(number) if number.is_integer() else number
        return value
    return check


def _one_of(choices: Iterable[str], *, any_case: bool = False) -> Check:
    names = list(choices)

    def check(value, where, report):
        name = value.strip().lower() if any_case and isinstance(value, str) else value
        if name not in names:
            report.problems.append(f"{where}: {not_one_of(value, names)}")
        return value
    return check


def _instrument(value, where, report):
    _label(value, where, report)  # a name, or a program number
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        if re.fullmatch(r"\s*[-+]?\d+\s*", str(value)):  # moved inside 0-127, with a warning
            return int(_number(PROGRAM.low, PROGRAM.high)(int(value), where, report))
        try:
            resolve_instrument(str(value))
        except SpecError as exc:
            report.problems.append(f"{where}: {exc}")
    return value


def _key(value, where, report):
    try:
        parse_key_name(str(value))
    except ValueError as exc:
        report.problems.append(f"{where}: {exc}")
    return value


def _groove(value, where, report):
    if not isinstance(value, str):
        return _text(value, where, report)
    grooves = library_grooves(report.library)
    if value not in grooves:
        report.problems.append(f"{where}: {value!r} isn't in the percussion library."
                               f"{did_you_mean(value, grooves)}")
    return value


def _fill(value, where, report):
    length = None if isinstance(value, bool) else re.fullmatch(
        r"(-?(\d+(\.\d*)?|\.\d+))\s*(beats?)?", str(value).strip().lower())
    if not length:
        report.problems.append(
            f"{where} should be a length in beats, like 4 or '2beats', not {value!r}.")
    elif float(length[1]) < 0:
        return _number(0.0)(float(length[1]), where, report)
    return value


# --- checks that hold other checks ----------------------------------------------------

def _list_of(item: Check) -> Check:
    def check(value, where, report):
        if not isinstance(value, list):
            report.problems.append(f"{where} should be a list, not {value!r}.")
            return value
        return [item(entry, f"{where} #{i + 1}", report) for i, entry in enumerate(value)]
    return check


def _or_none(inner: Check) -> Check:
    """``inner``, or left empty (``null``) for none."""
    def check(value, where, report):
        return value if value is None else inner(value, where, report)
    return check


def _or_blank(inner: Check) -> Check:
    """``inner``, or switched off with ``null``, ``false`` or ``""``."""
    def check(value, where, report):
        blank = value is None or value is False or value == ""
        return value if blank else inner(value, where, report)
    return check


def _group(settings: dict[str, Check]) -> Check:
    def check(value, where, report):
        if not isinstance(value, dict):
            report.problems.append(f"{where} should hold settings ({', '.join(settings)}), "
                                   f"not {value!r}.")
            return value
        return _check_settings(value, settings, f"{where}.", report)
    return check


def _parsed(parse: Callable[[str, Report], object]) -> Check:
    """Text in one of the token languages, read by ``parse(text, report)``: what
    it raises is the problem, after where it is."""
    def check(value, where, report):
        if not isinstance(value, str):
            return _text(value, where, report)
        try:
            parse(value, report)
        except (ValueError, SpecError) as exc:
            report.problems.append(f"{where}: {exc}")
        return value
    return check


_chords = _parsed(lambda text, r: key_roots(text))
_melody = _parsed(lambda text, r: parse_melody(text))
_drums = _parsed(lambda text, r: parse_pattern(text, r.drum_map()))
_stage = _parsed(lambda text, r: plan_percussion({"stages": [text]}, r.drum_map(), r.library))
_chord_rhythm = _parsed(lambda text, r: parse_chord_interrupters([text]))
_drum_letter = _parsed(lambda text, r: drum_note(text, r.drum_map()))


def _pocket(value, where, report):
    if isinstance(value, dict):
        for letter in value:
            _drum_letter(str(letter), where, report)
        return {letter: _number(0.0)(delay, f"{where}.{letter}", report)
                for letter, delay in value.items()}
    value = _text_within(Number(0.0))(value, where, report)  # the CLI's spelling: "c:0.03,d:0.02"
    if isinstance(value, str):
        _parsed(lambda text, r: parse_pocket_spec(text, r.drum_map()))(value, where, report)
    return value


# --- the format ----------------------------------------------------------------------

def _shared(setting: Setting) -> Check:
    """The check for a setting from the table. One that is empty by default can
    be left empty."""
    match setting.kind:
        case Flag():
            return _flag
        case Number(low, high) | NumberOrPath(Number(low, high)):
            return _number(low, high)  # a path's ends, each (MOVING says where it can be one)
        case Choice(names):
            return _one_of(names)
        case ListOf(names):
            check = _list_of(_one_of(names) if names else _text)
        case Text(Number() as limits):
            check = _text_within(limits)
        case _:
            check = _text
    return check if setting.default else _or_blank(check)


_mix = _group(dict.fromkeys(MIX_CONTROLS, _number(0, 127)))

def _or_fraction(inner: Check, low: float, high: float | None = None) -> Check:
    """``inner``, or a fraction of a beat written ``"2/3"``, kept as written, moved to
    ``low`` or ``high`` if it is past it."""
    def check(value, where, report):
        if not is_fraction(value):
            return inner(value, where, report)
        beats = number(value)
        used = clamp(Number(low, high), beats)
        if used != beats:
            report.warnings.append(out_of_range(where, beats, used))
            return used
        return value.replace(" ", "")
    return check


# The shared settings a song writes in its own way.
_OWN_FORM: dict[str, Check] = {
    "mix": _or_none(_group(dict.fromkeys(MIX_PARTS, _mix))),
    "instrument": _instrument,
    "voice_instrument": _or_blank(_group(dict.fromkeys(VOICE_ORDER, _instrument))),
    "perc_main_key": _or_blank(_groove),
    "perc_intr_keys": _or_blank(_list_of(_groove)),
    "perc_pocket": _or_blank(_pocket),
    "perc_main": _or_blank(_drums),
    "perc_interrupters": _or_blank(_list_of(_drums)),
    "perc_stages": _or_blank(_list_of(_stage)),
    "perc_ghost_note": _or_blank(_drum_letter),
    "chord_interrupters": _or_blank(_list_of(_chord_rhythm)),
    # beats a note, so a line can move in triplets: "2/3"
    **{setting.name: _or_fraction(_shared(setting), setting.kind.low, setting.kind.high)
       for setting in SETTINGS if setting.name in ("bass_step", "counterpoint_step")},
}

# Every shared setting's check, under its place in a song; a group is a dict.
_SHARED: dict = {}
for _setting in SETTINGS:
    if _setting.song:
        _put(_SHARED, _setting.song, _OWN_FORM.get(_setting.name) or _shared(_setting))

_share = _number(0.0, 1.0)

# These apply to the whole song, so only its ``defaults`` can set them.
SONG_WIDE: dict[str, Check] = {"pan_spread": _SHARED.pop("pan_spread")}

# The most beats a section can run, and the most times it repeats. Past them, the
# engine would lay out every beat before cutting the song at its longest; they're a
# safety limit.
MAX_BEATS = 40000
MAX_REPEAT = 9999

# The settings a section can move across its length, by their place in it: written as a
# path, "start:end", each moves in a straight line from its first beat to its last
# (musicgen.ramp). ``mix`` is every send of every part.
MOVING = ("tempo", "swing", "chord_length", "chord_fill_rate", "dynamics.intensity", "mix",
          "perc.fill_rate", "perc.ghost_rate", "lead.density", "lead.rests",
          "counterpoint.step", "counterpoint.suspension_prob",
          "counterpoint.anticipation_prob", "bass.step")


def _path(inner: Check) -> Check:
    """``inner``, or a path: two values ``inner`` takes, ``"start:end"``."""
    def check(value, where, report):
        if not (isinstance(value, str) and ":" in value):
            return inner(value, where, report)
        if value.count(":") != 1 or not all(ends(value)):
            report.problems.append(f"{where}: a path is two values, 'start:end', not {value!r}.")
            return value
        start, end = (inner(part, f"{where} ({side} of the path)", report)
                      for part, side in zip(ends(value), ("start", "end")))
        return ":".join(f"{end:g}" if isinstance(end, float) else str(end) for end in (start, end))
    return check


def _one_value(inner: Check) -> Check:
    """``inner``, where a setting that can move holds one value: under ``defaults``."""
    def check(value, where, report):
        if isinstance(value, str) and ":" in value:
            report.problems.append(f"{where}: a path ('start:end') goes in a section; "
                                   "defaults hold one value.")
            return value
        return inner(value, where, report)
    return check


def _chord_length(value, where, report):
    """A note length's letter, or a number of beats (a fraction, ``"2/3"``, too)."""
    if isinstance(value, str) and value.strip() in DUR_MAP:
        return value.strip()
    if is_fraction(value):
        return _or_fraction(_text, MIN_STEP, MAX_BEATS)(value, where, report)
    if isinstance(value, (int, float)) or isinstance(value, str) and re.fullmatch(
            r"\s*[-+]?(\d+(\.\d*)?|\.\d+)\s*", value):
        return _number(MIN_STEP, MAX_BEATS)(value, where, report)
    report.problems.append(f"{where}: {value!r} isn't one of {', '.join(DUR_MAP)}, or a number "
                           f"of beats.{did_you_mean(value, list(DUR_MAP))}")
    return value


# The shortest a chord or a layer's step can last: a 32nd note.
MIN_STEP = 0.125


def _whole(low: int, high: int) -> Check:
    """A whole number, rounded to one and moved to ``low`` or ``high`` if it is past
    it, each with a warning."""
    inner = _number(low, high)

    def check(value, where, report):
        value = inner(value, where, report)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value != round(value):
            report.warnings.append(f"{where}: {value:g} isn't a whole number, using {round(value)}.")
            return int(round(value))
        return int(value) if isinstance(value, float) and value.is_integer() else value
    return check


_PROCESS: dict[str, Check] = {
    "on": _one_of(MATERIALS),
    "kind": _one_of(KINDS),
    "from": _whole(1, MAX_REPEAT),
    "step": _whole(1, MAX_REPEAT),
    "back": _flag,
    "times": _whole(1, MAX_REPEAT),
    "beats": _number(MIN_STEP, MAX_BEATS),
}


def _process(value, where, report):
    """A process: ``on`` a material, of a ``kind``, with how it goes."""
    if not isinstance(value, dict):
        report.problems.append(f"{where} should hold settings ({', '.join(_PROCESS)}), "
                               f"not {value!r}.")
        return value
    out = _check_settings(value, _PROCESS, f"{where}.", report)
    for needed, choices in (("on", MATERIALS), ("kind", KINDS)):
        if needed not in value:
            report.problems.append(f"{where} needs {needed}: one of {', '.join(choices)}.")
    if value.get("kind") == "rotate":
        for only in ("from", "back"):
            if only in value:
                report.problems.append(f"{where}.{only} is for add and subtract: rotate starts "
                                       "where the material starts and comes back round to it.")
    if "times" in value and "beats" in value:
        report.problems.append(f"{where}: each pass lasts its times round or its beats, "
                               "not both.")
    return out


def _section_table(moving: bool) -> dict[str, Check]:
    """What a section can set. ``moving``: its settings in MOVING take paths (a
    section's, a block's, a form entry's); otherwise they hold one value
    (``defaults``)."""
    def ready(place: str, check: Check) -> Check:
        if place.split(".")[0] != "mix" and place not in MOVING:
            return check
        return _path(check) if moving else _one_value(check)

    def group(name: str, checks: dict[str, Check]) -> dict[str, Check]:
        return {key: ready(f"{name}.{key}", check) for key, check in checks.items()}

    mix = _group({part: _group(group("mix", dict.fromkeys(MIX_CONTROLS, _number(0, 127))))
                  for part in MIX_PARTS})
    return {
        "name": _label,
        "keys": _or_none(_chords),  # build_spec says which section is missing its chords
        "beats": _or_none(_number(1.0, MAX_BEATS)),
        "repeat": _or_none(_number(0.25, MAX_REPEAT)),
        **{name: _group(group(name, check)) if isinstance(check, dict) else ready(name, check)
           for name, check in _SHARED.items()},
        # a letter or beats in a section; under defaults, as on the rack, a letter
        "chord_length": ready("chord_length", _chord_length if moving else _SHARED["chord_length"]),
        "mix": _or_none(mix),
        "perc": _or_none(_group(group("perc", _SHARED["perc"]))),
        "feel": _or_blank(_one_of(FEEL_PRESETS, any_case=True)),
        "key": _or_blank(_key),
        "mode": _or_blank(_one_of(SCALES, any_case=True)),
        "melody": _or_blank(_melody),
        "melody_relative": _one_of(("key", "chord")),
        "lead": _or_blank(_group(group("lead", {
            "instrument": _instrument, "motif": _or_blank(_melody), "density": _share,
            "rests": _share, "register": _one_of(LEAD_REGISTERS, any_case=True)}))),
        "dynamics": _or_none(_group(group("dynamics", {"intensity": _number(0.0)}))),
        "transition": _or_none(_group({"fill": _or_blank(_fill), "crash": _or_none(_flag)})),
        **({"process": _or_none(_process)} if moving else {}),
    }


# What a section (or a block, or one form entry's overrides) can set.
SECTION: dict[str, Check] = _section_table(moving=True)

DEFAULTS: dict[str, Check] = {**_section_table(moving=False), **SONG_WIDE}


def _sections(value, where, report):
    if not isinstance(value, list):
        return value  # build_spec asks for a list
    out = []
    for i, section in enumerate(value):
        if isinstance(section, dict):  # build_spec reports one that isn't
            name = section.get("name")
            section = _check_settings(
                section, SECTION, f"Section {name!r}: " if name else f"Section {i + 1}: ", report)
        out.append(section)
    return out


def _blocks(value, where, report):
    if not isinstance(value, dict):
        return value
    out = {}
    for name, block in value.items():
        if isinstance(block, dict):
            block = _check_settings(block, SECTION, f"Block {name!r}: ", report)
        else:
            report.problems.append(
                f"Block {name!r} should hold a section's settings, not {block!r}.")
        out[name] = block
    return out


def _times(value, where, report):
    """How many times an occurrence plays in a row: a whole number, or a range
    ``"2:6"`` drawn each take. Past its limits it moves to them, and a range written
    backwards is read the right way round, each with a warning."""
    text = str(value).strip() if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""
    parts = text.split(":") if text else []
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        numbers = []
    if len(numbers) not in (1, 2) or not all(math.isfinite(n) for n in numbers):
        report.problems.append(f"{where} should be a number of times, or a range such as "
                               f"\"2:6\", not {value!r}.")
        return value
    used = []
    for count in numbers:
        whole = clamp(_TIMES, float(round(count)))
        if whole != count:
            hint = (" (a range goes in quotes: \"2:6\")"
                    if len(numbers) == 1 and count > _TIMES.high else "")
            report.warnings.append(out_of_range(where, count, whole) + hint)
        used.append(int(whole))
    if len(used) == 2 and used[0] > used[1]:
        report.warnings.append(f"{where}: \"{text}\" runs backwards, using "
                               f"\"{used[1]}:{used[0]}\".")
        used.reverse()
    return used[0] if len(used) == 1 or used[0] == used[1] else f"{used[0]}:{used[1]}"


_TIMES = Number(1, MAX_REPEAT)
_WEIGHT = _number(0.0)
_WALK_STEPS = _number(1, MAX_WALK)


def _weights(value: dict, where, report) -> dict:
    """``{name: weight}``: how likely each is, against the others."""
    out = {name: _WEIGHT(weight, f"{where}.{name}", report) for name, weight in value.items()}
    if out and not any(isinstance(w, (int, float)) and w > 0 for w in out.values()):
        report.problems.append(f"{where}: every weight is 0, so none can be drawn.")
    return out


@dataclass(frozen=True)
class _Entries:
    """What a form's entries name, and what an occurrence can set: a song's blocks and
    a section's settings, or a layer's cells and a step's, where a step can also be
    written in place (``inline`` recognises one, and ``step`` checks it)."""
    what: str = "block"
    table: dict | None = None
    inline: Callable[[object], bool] | None = None
    step: Check | None = None


def _form_entry(entry, where, report, kind: _Entries = _Entries()):
    """One entry of a form: a block's name; ``{name: settings}``, with ``times``
    among them; or a rule (``choose``, ``shuffle``, ``walk``), whose entries are
    checked in turn. The names are checked against the blocks afterwards. In a layer's
    steps (``kind``), a cell's name, or a step written in place."""
    what = kind.what
    if isinstance(entry, str):
        return entry
    if kind.inline and kind.inline(entry):
        return kind.step(entry, where, report)
    if not isinstance(entry, dict) or len(entry) != 1:
        written = ", a step," if kind.inline else ""
        report.problems.append(f"{where} should be a {what}'s name, {{{what}: settings}}{written} or "
                               f"one of {', '.join(RULES)}, not {entry!r}.")
        return entry
    (name, value), = entry.items()
    if name in ("choose", "shuffle"):
        if isinstance(value, list) and value:
            value = [_form_entry(item, f"{where} ({name} #{i + 1})", report, kind)
                     for i, item in enumerate(value)]
        elif name == "choose" and isinstance(value, dict) and value:
            value = _weights(value, f"{where} (choose)", report)
        else:
            report.problems.append(
                f"{where}: {name} takes a list of entries"
                + (f", or {{{what}: weight}}" if name == "choose" else "") + f", not {value!r}.")
        return {name: value}
    if name == "walk":
        return {name: _walk(value, f"{where} (walk)", report, what)}
    if isinstance(value, dict):
        settings = {key: v for key, v in value.items() if key != "times"}
        settings = _check_settings(settings, kind.table or SECTION, f"{where} ({name}): ", report)
        if "times" in value:
            settings["times"] = _times(value["times"], f"{where} ({name}): times", report)
        return {name: settings}
    if value:
        report.problems.append(f"{where} ({name}) should hold "
                               f"{'a step' if kind.inline else 'a section'}'s settings, not {value!r}.")
    return {name: value}


def _walk(value, where, report, what: str = "block"):
    if not isinstance(value, dict):
        report.problems.append(f"{where} should hold from, moves, and steps or until, not {value!r}.")
        return value
    known = ("from", "moves", "steps", "until")
    for key in value:
        if key not in known:
            report.problems.append(f"{where}: {key} isn't part of a walk.{did_you_mean(key, known)}"
                                   f" A walk has: {', '.join(known)}.")
    out = dict(value)
    if not isinstance(value.get("from"), str):
        report.problems.append(f"{where} needs from: the {what} it starts on.")
    moves = value.get("moves")
    if not isinstance(moves, dict) or not moves:
        report.problems.append(f"{where} needs moves: for each {what}, the {what}s it can go to next.")
    else:
        out["moves"] = {}
        for block, targets in moves.items():
            place = f"{where} moves.{block}"
            if isinstance(targets, list) and targets and all(isinstance(t, str) for t in targets):
                out["moves"][block] = targets
            elif isinstance(targets, dict) and targets:
                out["moves"][block] = _weights(targets, place, report)
            else:
                report.problems.append(f"{place} should list the {what}s it can go to, or "
                                       f"{{{what}: weight}}, not {targets!r}.")
                out["moves"][block] = targets
    has_steps, has_until = value.get("steps") is not None, value.get("until") is not None
    if has_steps == has_until:
        report.problems.append(f"{where} needs one end: steps (how many {what}s it plays) or "
                               "until: {seconds: N}.")
    elif has_steps:
        out["steps"] = _WALK_STEPS(value["steps"], f"{where} steps", report)
    elif isinstance(value["until"], dict) and set(value["until"]) == {"seconds"}:
        out["until"] = {"seconds": _seconds(value["until"]["seconds"], f"{where} until.seconds", report)}
    else:
        report.problems.append(f"{where} until should be {{seconds: N}}, not {value['until']!r}.")
    return out


def _form(value, where, report):
    if not isinstance(value, list):
        return value
    return [_form_entry(entry, f"Form entry {i + 1}", report) for i, entry in enumerate(value)]


def _named_in(form, label: str = "Form entry",
              inline: Callable[[object], bool] | None = None) -> list[tuple[str, str]]:
    """Every block a form names, with where: ``(name, where)``. ``inline``: a layer's
    steps written in place, which name nothing."""
    found = []

    def visit(entry, where):
        if isinstance(entry, str):
            found.append((entry, where))
        elif inline and inline(entry):
            return
        elif isinstance(entry, dict) and len(entry) == 1:
            (name, value), = entry.items()
            if name in ("choose", "shuffle"):
                for item in (value if isinstance(value, list) else value if isinstance(value, dict) else []):
                    visit(item, f"{where} ({name})")
            elif name == "walk" and isinstance(value, dict):
                moves = value.get("moves") if isinstance(value.get("moves"), dict) else {}
                if isinstance(value.get("from"), str):
                    found.append((value["from"], f"{where} (walk from)"))
                for block, targets in moves.items():
                    found.append((block, f"{where} (walk moves)"))
                    for target in targets if isinstance(targets, (list, dict)) else []:
                        found.append((target, f"{where} (walk moves.{block})"))
            elif name not in RULES:
                found.append((name, where))

    for i, entry in enumerate(form if isinstance(form, list) else []):
        visit(entry, f"{label} {i + 1}")
    return found


def _check_form_names(song: dict, report: Report) -> None:
    """A form names only blocks there are, and a walk can always move on."""
    blocks = song.get("blocks") if isinstance(song.get("blocks"), dict) else {}
    for name in blocks:
        if name in RULES:
            report.problems.append(f"Block {name!r}: {name} is a rule of the form; give the "
                                   "block another name.")
    if blocks:
        _check_names(song.get("form"), blocks, report)


def _check_names(form, blocks: dict, report: Report, what: str = "block",
                 label: str = "Form entry", inline: Callable[[object], bool] | None = None) -> None:
    """A form names only ``blocks`` there are, and a walk can always move on."""
    for name, where in _named_in(form, label, inline):
        if str(name) not in blocks:
            listed = f", which isn't one of {', '.join(blocks)}" if blocks else f": there are no {what}s"
            report.problems.append(f"{where} names the {what} {name!r}{listed}."
                                   f"{did_you_mean(name, blocks)}")

    def walks(entry):
        if isinstance(entry, list):
            for item in entry:
                yield from walks(item)
        elif isinstance(entry, dict) and len(entry) == 1:
            (name, value), = entry.items()
            if name == "walk" and isinstance(value, dict) and isinstance(value.get("moves"), dict):
                yield value
            elif name in ("choose", "shuffle") and isinstance(value, list):
                yield from walks(value)

    for walk in walks(form):
        moves = walk["moves"]
        ends = [walk.get("from")] + [t for targets in moves.values()
                                     if isinstance(targets, (list, dict)) for t in targets]
        for block in dict.fromkeys(end for end in ends if isinstance(end, str)):
            if block in blocks and block not in moves:
                report.problems.append(f"The walk can reach {block!r} but has no moves from "
                                       "it: list where it goes next under moves.")


def _defaults(value, where, report):
    if isinstance(value, dict):
        return _check_settings(value, DEFAULTS, "defaults.", report)
    report.problems.append(f"defaults should hold settings, not {value!r}.")
    return value


# What a layer's step can set: how long it plays, and one of a melody or drums (or
# neither, for a silence), and a process that changes them each pass.
LAYER_STEP: dict[str, Check] = {
    "beats": _or_none(_number(MIN_STEP, MAX_BEATS)),
    "melody": DEFAULTS["melody"],
    "perc": DEFAULTS["perc"],
    "process": _or_none(_process),
    **{name: DEFAULTS[name] for name in ("key", "mode", "melody_relative")},
}


def _step(value, where, report, *, cell: bool = False):
    """A step: written in place in a layer's ``steps`` (with ``times`` among its
    settings), or one of its ``cells``."""
    if not isinstance(value, dict):
        report.problems.append(f"{where} should hold a step's settings (beats, and a "
                               f"melody or perc), not {value!r}.")
        return value
    step = _check_settings({k: v for k, v in value.items() if k != "times"}, LAYER_STEP,
                           f"{where}: ", report)
    if "times" in value:
        if cell:
            report.problems.append(f"{where}: times goes where the cell is played, in steps: "
                                   "{cell: {times: 3}}.")
        else:
            step["times"] = _times(value["times"], f"{where}: times", report)
    process = step.get("process")
    if step.get("beats") is None and not process:
        report.problems.append(f"{where} needs beats: how long it plays (or a process, for "
                               "one run of it).")
    if step.get("melody") and step.get("perc"):
        report.problems.append(f"{where} has a melody and perc: a step plays one "
                               "of them, or neither for a silence.")
    if isinstance(process, dict) and process.get("on") == "keys":
        report.problems.append(f"{where}: a layer has no chords of its own: a step's "
                               "process is on its melody or drums.")
    return step


def _cells(value, where, report):
    """A layer's steps by name, for its ``steps`` to play as a form plays blocks."""
    if not isinstance(value, dict) or not value:
        report.problems.append(f"{where} should name steps, {{name: step}}, not {value!r}.")
        return value
    out = {}
    for name, cell in value.items():
        if name in RULES or name in LAYER_STEP or name == "times":
            report.problems.append(f"{where} {name!r}: {name} means something in a step; "
                                   "give the cell another name.")
        out[name] = _step(cell, f"{where} {name!r}", report, cell=True)
    return out


def _layer_steps(steps, cells: dict, where: str, report: Report) -> list:
    """A layer's ``steps``, as a form: steps written in place, its cells by name, and
    the form's rules (``times``, ``choose``, ``shuffle``, ``walk``)."""
    if not isinstance(steps, list) or not steps:
        report.problems.append(f"{where} should be a list of steps, each with beats, "
                               f"not {steps!r}.")
        return steps

    def inline(entry) -> bool:
        if not isinstance(entry, dict):
            return False
        if len(entry) != 1:
            return True
        name, = entry
        return name not in RULES and name not in cells and (name in LAYER_STEP or name == "times")

    kind = _Entries(what="cell", table=LAYER_STEP, inline=inline, step=_step)
    out = [_form_entry(entry, f"{where} #{i + 1}", report, kind) for i, entry in enumerate(steps)]
    _check_names(out, cells, report, what="cell", label=f"{where} #", inline=inline)
    return out


# What a layer can set. Its key, mode and melody_relative are its steps' unless a
# step says otherwise. Its steps are checked with its cells (_layers).
LAYER: dict[str, Check] = {
    "name": _label,
    "instrument": _instrument,
    "mix": _or_none(_mix),
    "cells": _or_none(_cells),
    "steps": lambda value, where, report: value,
    **{name: DEFAULTS[name] for name in ("key", "mode", "melody_relative")},
}


def _written_steps(entries) -> list:
    """Every step a layer's ``steps`` write in place, however deep in its rules."""
    found = []
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and len(entry) == 1 and next(iter(entry)) in ("choose", "shuffle"):
            found += _written_steps(next(iter(entry.values())))
        elif isinstance(entry, dict) and (len(entry) != 1 or next(iter(entry)) in LAYER_STEP):
            found.append(entry)
    return found


def _layers(value, where, report):
    if not isinstance(value, list):
        report.problems.append(f"layers should be a list of layers, not {value!r}.")
        return value
    out, names, melodic = [], set(), 0
    for i, layer in enumerate(value):
        if not isinstance(layer, dict):
            report.problems.append(f"Layer {i + 1} should hold a layer's settings (name, "
                                   f"steps), not {layer!r}.")
            out.append(layer)
            continue
        name = layer.get("name")
        prefix = f"Layer {name!r}" if name is not None else f"Layer {i + 1}"
        layer = _check_settings(layer, LAYER, f"{prefix}: ", report)
        cells = layer.get("cells") if isinstance(layer.get("cells"), dict) else {}
        if "steps" in layer:
            layer["steps"] = _layer_steps(layer["steps"], cells, f"{prefix}: steps", report)
        if name is None or str(name).strip() == "":
            report.problems.append(f"{prefix} needs a name.")
        elif str(name) in MIX_PARTS:
            report.problems.append(f"{prefix}: every song has a part called {name!r} "
                                   "already: give the layer another name.")
        elif str(name) in names:
            report.problems.append(f"{prefix}: two layers are called {name!r}.")
        names.add(str(name))
        if "steps" not in layer:
            report.problems.append(f"{prefix} needs steps: what it plays, and for how long.")
        steps = [*cells.values(), *_written_steps(layer.get("steps"))]
        steps = [s for s in steps if isinstance(s, dict)]
        drums = any(s.get("perc") for s in steps)
        if drums and any(s.get("melody") for s in steps):
            report.problems.append(f"{prefix} plays a melody and drums: make them two layers.")
        elif drums:
            report.warnings += [f"{prefix}: {setting} does nothing: a drum layer plays on the "
                                "drum channel, with the drums' instrument and mix."
                                for setting in ("instrument", "mix") if layer.get(setting)]
        else:
            melodic += 1
        out.append(layer)
    if melodic > len(LAYER_CHANNELS):
        report.problems.append(f"The song has {melodic} melodic layers: there are channels "
                               f"for {len(LAYER_CHANNELS)}.")
    return out


_seconds = _shared(next(s for s in SETTINGS if s.name == "seconds"))

# The top level of a song file.
SONG: dict[str, Check] = {
    "title": _or_none(_label),
    "description": _or_none(_label),
    "tempo": DEFAULTS["tempo"],
    "soundfont": _or_none(_text),
    "length": _or_none(_group({"seconds": _seconds})),
    "defaults": _or_none(_defaults),
    "sections": _sections,
    "blocks": _blocks,
    "form": _form,
    "layers": _or_none(_layers),
}


def _bars_are_beats(bars: object) -> str:
    """What to write instead of a song's old ``bars``, which counted four beats each."""
    if isinstance(bars, (int, float)) and not isinstance(bars, bool):
        return f"bars is gone: lengths are in beats. Write beats: {bars * 4:g}."
    return "bars is gone: lengths are in beats, four to each bar."


def _check_settings(values: dict, settings: dict[str, Check], prefix: str,
                    report: Report) -> dict:
    """Check each of ``values`` with the setting it names, and return the
    values to use; ``prefix`` says where they are in the song."""
    out = {}
    for name, value in values.items():
        check = settings.get(name)
        if check:
            value = check(value, f"{prefix}{name}", report)
        elif settings is SONG and name in DEFAULTS:
            report.problems.append(f"'{name}' goes under 'defaults' (or in a section).")
        elif settings is SECTION and name in SONG_WIDE:
            report.problems.append(
                f"{prefix}{name} is set for the whole song: put it under 'defaults'.")
        elif name == "bars" and "beats" in settings:
            report.problems.append(f"{prefix}{_bars_are_beats(value)}")
        else:
            report.problems.append(f"{prefix}{name} isn't a setting.{did_you_mean(name, settings)}"
                                   f" Settings here: {', '.join(settings)}.")
        out[name] = value
    return out


def check_song(song: object, library: str | None = None) -> tuple[dict, list[str]]:
    """``song`` (a parsed song file) with every out-of-range number moved to its
    nearest limit, and a warning for each. ``song`` itself is left as it is.
    ``library`` is the percussion library whose grooves it can name (default:
    the bundled one).

    Raises :class:`errors.InvalidSongError` listing, one per line, every setting
    that doesn't exist or has a value it can't take.

    >>> check_song({"sections": [{"name": "A", "keys": "C", "tempo": 5000}]})[1]
    ["Section 'A': tempo: 5000 is above the maximum, using 960."]
    >>> check_song({"sections": [{"name": "A", "keys": "C", "bass": {"style": "wlaking"}}]})
    Traceback (most recent call last):
    ...
    musicgen.errors.InvalidSongError: Section 'A': bass.style: 'wlaking' isn't one of \
follow, none, root, octaves, fifths, walking, arp. Did you mean 'walking'?
    """
    if not isinstance(song, dict):
        raise InvalidSongError("Song file must be a mapping at the top level.")
    report = Report(library=library)
    checked = _check_settings(song, SONG, "", report)
    if checked.get("form"):
        _check_form_names(checked, report)
    if report.problems:
        raise InvalidSongError("\n".join(report.problems))
    return checked, report.warnings
