# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The generation parameters: what a spec can say, and how it is resolved.

The settings themselves are defined in :mod:`musicgen.settings`;
:func:`build_parser` turns that table into the CLI's flags. The helpers here
resolve a parsed spec before rendering — ``--vamp`` expansion, settings that
depend on each other (:func:`apply_arg_normalization`), song-arrangement
overrides, key presets — and take an ``is_set(dest)`` predicate so each front end decides what counts
as explicitly set (CLI: the flag is in ``argv``; API: the key is in the spec).
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import threading

from musicgen.errors import InvalidPresetError, SpecError
from musicgen.paths import LIBRARY_DIR
from musicgen.settings import SETTINGS, Choice, Flag, ListOf, Number, Text
from musicgen.song_schema import from_song, to_song

__all__ = [
    "KEY_PRESETS_PATH",
    "load_key_presets", "resolve_keys_preset", "build_parser", "apply_vamp",
    "cli_set_predicate", "apply_arg_normalization", "song_overrides_from_args",
    "args_from_song_defaults",
]

KEY_PRESETS_PATH = LIBRARY_DIR / "keys_presets.json"

_KEY_PRESETS_CACHE: dict[str, list[str]] | None = None
_KEY_PRESETS_LOCK = threading.Lock()


def load_key_presets(force_reload: bool = False) -> dict[str, list[str]]:
    """Load key presets from library/keys_presets.json (cached, thread-safe)."""

    global _KEY_PRESETS_CACHE
    with _KEY_PRESETS_LOCK:
        if _KEY_PRESETS_CACHE is not None and not force_reload:
            return _KEY_PRESETS_CACHE

    if not KEY_PRESETS_PATH.exists():
        with _KEY_PRESETS_LOCK:
            _KEY_PRESETS_CACHE = {}
            return _KEY_PRESETS_CACHE

    try:
        with open(KEY_PRESETS_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Failed to load key presets: {exc}") from exc

    presets_raw = data.get("presets", {})
    out: dict[str, list[str]] = {}
    if isinstance(presets_raw, dict):
        for name, payload in presets_raw.items():
            if not isinstance(name, str):
                continue
            seq: list[str] | None = None
            if isinstance(payload, dict):
                if 'keys' in payload:
                    raw_seq = payload.get('keys')
                    if isinstance(raw_seq, list):
                        seq = raw_seq
                elif 'blocks' in payload:
                    blocks = payload.get('blocks')
                    if isinstance(blocks, list):
                        flattened: list[str] = []
                        for block in blocks:
                            if isinstance(block, dict):
                                sequence = block.get('sequence')
                                repeat = block.get('repeat', 1)
                            else:
                                sequence = block
                                repeat = 1
                            if not isinstance(sequence, list):
                                continue
                            cleaned_seq = [str(item).strip() for item in sequence if isinstance(item, str) and item.strip()]
                            if not cleaned_seq:
                                continue
                            repeat = int(repeat) if isinstance(repeat, (int, float)) else 1
                            repeat = max(1, repeat)
                            flattened.extend(cleaned_seq * repeat)
                        if flattened:
                            seq = flattened
                else:
                    # fallback to preview if provided
                    raw_seq = payload.get('preview')
                    if isinstance(raw_seq, list):
                        seq = raw_seq
            else:
                if isinstance(payload, list):
                    seq = payload
            if not seq:
                continue
            cleaned = [item.strip() for item in seq if isinstance(item, str) and item.strip()]
            if cleaned:
                out[name] = cleaned

    with _KEY_PRESETS_LOCK:
        _KEY_PRESETS_CACHE = out
    return out


def resolve_keys_preset(args) -> str | None:
    """Expand ``--keys-preset NAME`` into ``args.keys`` in place; return the
    preset name used (``None`` when no preset was asked for). Raises
    :class:`errors.InvalidPresetError` for an unknown name."""
    name = getattr(args, "keys_preset", None)
    if not name:
        return None
    preset = load_key_presets().get(name)
    if not preset:
        raise InvalidPresetError(f"Unknown keys preset '{name}'")
    args.keys = ",".join(preset)
    return name


def build_parser() -> argparse.ArgumentParser:
    """The CLI's parser: one flag per :data:`settings.SETTINGS` entry. An
    on/off setting that is on by default also gets a ``--no-`` flag."""
    ap = argparse.ArgumentParser(
        description="Harmony + percussion generator (independent parts, SATB, interrupters).")
    for setting in SETTINGS:
        option, default = setting.option, copy.copy(setting.default)
        about = {"dest": setting.name, "default": default, "help": setting.help}
        match setting.kind:
            case Flag():
                ap.add_argument(option, action="store_true", **about)
                if default:
                    ap.add_argument("--no-" + option.removeprefix("--"), action="store_false",
                                    dest=setting.name, default=default,
                                    help=f"Turn off {option}.")
            case Number(whole=whole):
                ap.add_argument(option, type=int if whole else float, **about)
            case Choice(names):
                ap.add_argument(option, choices=list(names), **about)
            case ListOf(repeats=True):
                ap.add_argument(option, action="append", metavar=setting.metavar, **about)
            case ListOf(names):
                ap.add_argument(option, nargs="+" if names else "*",
                                choices=list(names) or None, **about)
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
    ...     random_roots=False, full_progression=False, keys_preset=None)
    >>> apply_vamp(a, lambda dest: False)
    >>> a.keys
    'C::maj7'
    """
    vamp = (getattr(args, "vamp", None) or "").strip()
    if not vamp:
        return
    conflicts = [flag for dest, flag in (
        ("song", "--song"), ("random_roots", "--random-roots"),
        ("full_progression", "--full-progression"),
        ("keys_preset", "--keys-preset"))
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
    counterpoint_forced_split = False
    if args.satb_style in ("counterpoint", "arpeggio") and not args.split_stems:
        args.split_stems = True
        counterpoint_forced_split = True

    # Dense voicing sounds every chord tone on one ensemble channel/timbre.
    if args.voicing == "dense":
        args.split_stems = False
    return counterpoint_forced_split


# Settings a song has that the CLI and the web rack don't change in it yet.
_NOT_CONNECTED = frozenset((
    "chords", "chords_order", "counterpoint_step", "counterpoint_suspension_prob",
    "counterpoint_anticipation_prob", "perc_interrupters"))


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
    values = {s.name: getattr(args, s.name) for s in SETTINGS
              if s.song and s.name not in _NOT_CONNECTED and include(s.name)}
    if values.get("perc_main", "") is None:
        del values["perc_main"]  # not set: keep the song's own groove
    if getattr(args, "no_perc", False):
        values["perc_main"] = ""  # explicit silence (gap-analysis I1)
    return to_song(values)


def args_from_song_defaults(defaults: dict) -> dict:
    """The reverse of :func:`song_overrides_from_args`: a song's resolved
    defaults (:func:`musicgen.arrangement.resolve_defaults`) as parameter
    values, ``{dest: value}``.

    Every parameter that can override a song is stated, so comparing against
    these values tells which ones the user changed.
    """
    return {**from_song(defaults), "no_perc": False}
