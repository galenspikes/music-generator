# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The generation parameters: what a spec can say, and how it is resolved.

The settings themselves are defined in :mod:`musicgen.settings`;
:func:`build_parser` turns that table into the CLI's flags. The helpers here
resolve a parsed spec before rendering — ``--vamp`` expansion, settings that
depend on each other (:func:`apply_arg_normalization`), song-arrangement
overrides — and take an ``is_set(dest)`` predicate so each front end decides what counts
as explicitly set (CLI: the flag is in ``argv``; API: the key is in the spec).
"""
from __future__ import annotations

import argparse
import copy
import sys
import textwrap

from musicgen.errors import SpecError
from musicgen.settings import (
    SETTINGS, Choice, Flag, ListOf, Number, NumberOrPath, Text, help_text, read_value, split_stems_on)
from musicgen.song_schema import NONE_BY_DEFAULT, from_song, to_song
from musicgen.suggest import did_you_mean, not_one_of

__all__ = [
    "build_parser", "apply_vamp",
    "cli_set_predicate", "apply_arg_normalization", "song_overrides_from_args",
    "args_from_song_defaults",
]

class _Help(argparse.HelpFormatter):
    """Wraps help between words, never inside one: a flag a help names (--split-stems)
    stays whole."""

    def _split_lines(self, text, width):
        return textwrap.wrap(" ".join(text.split()), width, break_on_hyphens=False)


class _Parser(argparse.ArgumentParser):
    """Says what's wrong in one line, without the page of usage, and points
    at the nearest flag when one is misspelled."""

    def error(self, message):
        self.exit(2, f"{self.prog}: error: {message}\n")

    def parse_args(self, args=None, namespace=None):
        parsed, extras = self.parse_known_args(args, namespace)
        if extras and extras[0].startswith("-"):
            flag = extras[0].split("=")[0]
            flags = [option for action in self._actions for option in action.option_strings]
            self.error(f"there's no {flag}.{did_you_mean(flag, flags)}")
        if extras:
            self.error(f"unrecognized arguments: {' '.join(extras)}")
        return parsed


def _one_of(names: tuple[str, ...]):
    """An argparse ``type`` that turns a misspelled name into the shared
    "isn't one of ... Did you mean" message."""
    def check(value: str) -> str:
        if value not in names:
            raise argparse.ArgumentTypeError(not_one_of(value, names))
        return value
    return check


def _number_or_path(setting):
    """An argparse ``type`` for a number, or a path of two (``"0.1:0.6"``)."""
    def check(value: str):
        try:
            return read_value(setting, value)
        except SpecError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from None
    return check


def build_parser() -> argparse.ArgumentParser:
    """The CLI's parser: one flag per :data:`settings.SETTINGS` entry. An
    on/off setting that is on by default also gets a ``--no-`` flag."""
    ap = _Parser(
        formatter_class=_Help,
        description="Harmony + percussion generator (independent parts, SATB, interrupters).")
    for setting in SETTINGS:
        option, default = setting.option, copy.copy(setting.default)
        about = {"dest": setting.name, "default": default, "help": help_text(setting, "cli")}
        match setting.kind:
            case Flag():
                ap.add_argument(option, action="store_true", **about)
                if default:
                    ap.add_argument("--no-" + option.removeprefix("--"), action="store_false",
                                    dest=setting.name, default=default,
                                    help=f"Turn off {option}.")
            case Number(whole=whole):
                ap.add_argument(option, type=int if whole else float, **about)
            case NumberOrPath():
                ap.add_argument(option, type=_number_or_path(setting),
                                metavar="N or START:END", **about)
            case Choice(names):
                ap.add_argument(option, type=_one_of(names), choices=names, **about)
            case ListOf(repeats=True):
                ap.add_argument(option, action="append", metavar=setting.metavar, **about)
            case ListOf(names):
                ap.add_argument(option, nargs="+" if names else "*",
                                type=_one_of(names) if names else None,
                                choices=names or None, **about)
            case Text():
                ap.add_argument(option, metavar=setting.metavar, **about)
    return ap


def apply_vamp(args, is_set) -> None:
    """Expand ``--vamp CHORDS`` in place: the literal "just hold this" call.

    Sets ``keys`` to CHORDS. Everything else a vamp wants (a static voicing,
    no drums, no interrupters) is the ground state already (musicgen.ground),
    so other flags apply as usual; what this adds is refusing flags that pick
    the chords some other way.

    ``is_set(dest) -> bool`` says whether the caller explicitly set a flag
    (CLI: it's in argv; API: it's in the spec).
    Raises :class:`SpecError` for flags that contradict a literal vamp.
    No-op when ``args.vamp`` is unset. Shared by the CLI and the web API.

    >>> import argparse
    >>> a = argparse.Namespace(vamp="C::maj7", song=None, keys=None,
    ...     random_roots=False, full_progression=False)
    >>> apply_vamp(a, lambda dest: False)
    >>> a.keys
    'C::maj7'
    """
    vamp = (getattr(args, "vamp", None) or "").strip()
    if not vamp:
        return
    conflicts = [flag for dest, flag in (
        ("song", "--song"), ("random_roots", "--random-roots"),
        ("full_progression", "--full-progression"))
        if getattr(args, dest, None)]
    if is_set("keys") and args.keys and args.keys.strip() != vamp:
        conflicts.append("--keys")
    if conflicts:
        raise SpecError(
            f"--vamp holds one literal chord sequence; it can't be combined "
            f"with {', '.join(conflicts)}.")
    args.keys = vamp


def cli_set_predicate(ap, args, argv=None):
    """Return ``is_set(dest) -> bool`` for CLI-parsed ``args``: true when the
    value differs from the parser default or one of the flag's option strings
    appears in ``argv`` (so an explicit value equal to the default counts)."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    flags_by_dest: dict = {}
    for action in ap._actions:
        flags_by_dest.setdefault(action.dest, []).extend(action.option_strings)

    def is_set(dest: str) -> bool:
        if getattr(args, dest, None) != ap.get_default(dest):
            return True
        flags = flags_by_dest.get(dest, ())
        return any(tok == f or tok.startswith(f + "=")
                   for tok in tokens for f in flags)
    return is_set


def apply_arg_normalization(args) -> bool:
    """Settle the settings that depend on each other, in place.

    Shared by the CLI and the web API so both honour the same guardrails
    (counterpoint forces split stems; dense voicing disables them). Returns
    whether split-stems was force-enabled by the counterpoint style.
    """
    forced = not args.split_stems and args.voicing != "dense" and split_stems_on(args)
    args.split_stems = split_stems_on(args)
    return forced


def song_overrides_from_args(args, include) -> dict:
    """Build the arrangement-override dict from parsed args, shared by the CLI
    and the web API.

    ``include(dest) -> bool`` decides whether a parameter contributes an
    override, so a song's authored defaults aren't clobbered by values nobody
    chose. The CLI passes :func:`cli_set_predicate` (true only for flags the
    user actually set); the web API, whose UI posts every control, passes true
    only for values that differ from the song's own
    (:func:`args_from_song_defaults`).
    """
    values = {s.name: getattr(args, s.name) for s in SETTINGS if s.song and include(s.name)}
    # None is "not set": keep the song's own. For these it means "none".
    values = {name: value for name, value in values.items()
              if value is not None or name in NONE_BY_DEFAULT}
    return to_song(values)


def args_from_song_defaults(defaults: dict) -> dict:
    """The reverse of :func:`song_overrides_from_args`: a song's resolved
    defaults (:func:`musicgen.arrangement.resolve_defaults`) as parameter
    values, ``{dest: value}``.

    Every parameter that can override a song is stated, so comparing against
    these values tells which ones the user changed.
    """
    return {**from_song(defaults), "no_perc": False}
