# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The web API's view of the settings table (:mod:`musicgen.settings`):
reading a JSON spec into the namespace the engine takes, and describing every
setting on the rack for the UI (panel, control, range, help).
"""

from __future__ import annotations

import argparse

from musicgen.arrangement import resolve_defaults
from musicgen.feel import FEEL_PRESETS
from musicgen.params import args_from_song_defaults, build_parser
from musicgen.settings import (
    SETTINGS, Choice, Flag, ListOf, Number, NumberOrPath, Setting, clamp_settings, feel_settings, help_text,
    read_value)

__all__ = ["feel_controls", "namespace_from_spec", "parameter_schema", "song_values"]


def namespace_from_spec(spec: dict | None) -> argparse.Namespace:
    """The engine's namespace for a JSON spec: every setting's default, then
    the spec's values. Keys that aren't settings are ignored, so a preset saved
    when there were others still loads."""
    args = build_parser().parse_args([])
    for setting in SETTINGS:
        if setting.name in (spec or {}):
            setattr(args, setting.name, read_value(setting, spec[setting.name]))
    return args


def song_values(song: dict) -> dict:
    """What a song document itself sets each parameter to: the values the rack
    shows for it, and the ones :func:`generator_api.generate` compares a spec
    against to find what the user changed. Out-of-range ones are at their limits,
    as they play."""
    values = argparse.Namespace(**args_from_song_defaults(resolve_defaults(song)))
    clamp_settings(values)
    return vars(values)


def feel_controls() -> dict[str, dict]:
    """Each feel (:mod:`musicgen.feel`) as values for the rack's controls: every
    control any feel names, at this feel's value, or where a song without a feel
    has it. Pressing a feel on the rack sets these, so ``tight`` after ``funk``
    stops the bass locking to the kick, as ``tight`` in a song file would."""
    controls = [setting.name for setting in feel_settings()]
    feels = {}
    for name in FEEL_PRESETS:
        values = song_values({"defaults": {"feel": name}})
        feels[name] = {control: values[control] for control in controls}
    return feels


def _kind_and_control(setting: Setting) -> tuple[str, str]:
    """What the UI calls a setting's kind, and the usual control for it."""
    match setting.kind:
        case Flag():
            return "bool", "toggle"
        case Number(whole=True):
            return "int", "slider"
        case Number():
            return "float", "knob"
        case NumberOrPath():
            return "path", "knob"
        case Choice(names):
            return "choice", "segmented" if len(names) <= 4 else "dropdown"
        case ListOf(names):
            return ("multichoice", "chips") if names else ("list", "taglist")
    return "str", "text"


def parameter_schema() -> list[dict]:
    """Every setting on the rack, described for the UI."""
    out = []
    for setting in SETTINGS:
        rack = setting.rack
        if rack is None:
            continue
        kind, control = _kind_and_control(setting)
        entry = {
            "name": setting.name,
            "label": rack.label,
            "flag": setting.option,
            "song": setting.song,
            "kind": kind,
            "choices": list(getattr(setting.kind, "names", ())) or None,
            "default": setting.default,
            "help": help_text(setting, "rack"),
            "group": rack.panel,
            "control": rack.control or control,
            "applies_to_songs": setting.applies_to_songs,
        }
        travel = {"min": rack.low, "max": rack.high, "step": rack.step, "log": rack.log or None,
                  "multiline": rack.multiline or None, "empty": rack.empty or None}
        entry.update({key: value for key, value in travel.items() if value is not None})
        out.append(entry)
    return out
