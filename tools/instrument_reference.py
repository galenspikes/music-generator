# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Writes docs/reference/instrument-controls.md: every control in the instrument's Editor
tab, in its groups, from the engine's own description of each: the settings table in
:mod:`musicgen.settings`, which the instrument's rack is made from too.

Run ``python -m tools.instrument_reference`` (or ``make controls``) after a setting
changes; tests/test_instrument_reference.py fails until the page is rewritten.
"""

from __future__ import annotations

from pathlib import Path

from musicgen.feel import FEEL_PRESETS
from musicgen.settings import (
    SETTINGS, Choice, Flag, ListOf, Number, NumberOrPath, Setting, feel_settings, help_text)

PAGE = Path(__file__).resolve().parents[1] / "docs" / "reference" / "instrument-controls.md"

# The Editor's modules, in the order a phone's module picker lists them (GROUP_ORDER in
# webapp/frontend/src/EditorRack.jsx; a test keeps the two the same).
GROUPS = ["Chords", "Drums", "Voices", "Bass", "Lead", "Feel", "Time", "Mix"]
# The controls on the top bar, on every tab, instead of in a module (TOP_BAR in
# EditorRack.jsx; a test keeps the two the same).
TOP_BAR = ("bpm",)
# Where the instrument starts that the engine leaves open: a fixed seed, so one change
# at a time is heard against the same take (FIRST_SEED in webapp/frontend/src/hooks/
# usePatch.js; a test keeps the two the same).
INSTRUMENT_STARTS = {"seed": 42}
# The feel buttons sit just before this control (the Feel module in EditorRack.jsx; a
# test keeps the two the same). They're a shortcut, not a setting.
FEEL_BEFORE = "swing"


def controls() -> list[Setting]:
    """The settings the Editor shows, in the order of the settings table."""
    return [setting for setting in SETTINGS if setting.rack is not None]


def label(setting: Setting) -> str:
    """A control's name as the instrument shows it."""
    return setting.rack.label


def _number(value) -> str:
    return f"{value:g}" if isinstance(value, float) else str(value)


def _takes(setting: Setting) -> str | None:
    """What a switch, dial or choice can be set to: a dial's travel in the instrument,
    which can be narrower than what the engine takes. A text or a list says what it
    takes in its own description."""
    rack = setting.rack
    match setting.kind:
        case Flag():
            return "on or off"
        case Number() if rack.low is not None:
            return f"{_number(rack.low)} to {_number(rack.high)}"
        case NumberOrPath() if rack.low is not None:
            return (f"{_number(rack.low)} to {_number(rack.high)}, or a ramp from a start to "
                    "an end")
        case Choice(names):
            return ", ".join(f"`{c}`" for c in names)
        case ListOf(names) if names:
            return "any of " + ", ".join(f"`{c}`" for c in names)
    return None


def _starts(setting: Setting) -> str:
    value = INSTRUMENT_STARTS.get(setting.name, setting.default)
    match value:
        case None | "" | [] | ():
            return "empty"
        case bool():
            return "on" if value else "off"
        case list() | tuple():
            return ", ".join(f"`{v}`" for v in value)
        case str():
            return f"`{value}`"
    return _number(value)


def _feel() -> list[str]:
    names = [f"`{name}`" for name in FEEL_PRESETS]
    sets = [f"**{label(setting)}**" for setting in feel_settings()]
    return [
        "", "### Feel", "",
        f"Sets {', '.join(sets[:-1])} and {sets[-1]} to one feel's values. The feel they "
        "match is lit; turn one of them and it goes out.",
        "",
        f"**Takes:** {', '.join(names[:-1])} or {names[-1]}. A shortcut, not a setting: a "
        "saved groove keeps the values it set, and the command line has no feel. A song file "
        "names one with `feel:` ([Song format](song-format.md#section-settings)).",
    ]


def render() -> str:
    params = controls()
    unknown = sorted({p.rack.panel for p in params} - set(GROUPS))
    if unknown:
        raise ValueError(f"groups the Editor doesn't show: {unknown}")
    out = [
        "---",
        "description: Every control in the instrument's Editor, what it does, what it takes and where it "
        "starts, with its name in a song file and on the command line.",
        "---",
        "",
        "<!-- Written by tools/instrument_reference.py (make controls) from the engine's",
        "     settings: change those, not this file. -->",
        "",
        "# The instrument's controls",
        "",
        "*Reference — every control in the [instrument](https://galenspikes.github.io/music-generator/app/)'s",
        "**Editor** tab, in its modules, with what each does, what it takes, where it starts and",
        "its names in a song file and on the command line. The **?** beside a control in the",
        "instrument says the same. For a tour of the instrument, see",
        "[Use the web instrument](../how-to/use-the-web-instrument.md).*",
        "",
        "A number the engine can't take plays at the nearest one it can, and a warning says so.",
        "Controls marked *not in songs* are greyed out while a song is open: the song sets",
        "them itself. Each control is also a flag of the [command line](cli-reference.md).",
    ]
    for group in GROUPS:
        members = [p for p in params if p.rack.panel == group]
        if not members:
            continue
        out += ["", f"## {group}"]
        for param in members:
            if param.name == FEEL_BEFORE:
                out += _feel()
            takes = _takes(param)
            facts = [f"**Takes:** {takes}."] if takes else []
            facts.append(f"**Starts at:** {_starts(param)}.")
            if not param.applies_to_songs:
                facts.append("*Not in songs.*")
            if param.name in TOP_BAR:
                facts.append("*On the top bar, on every tab.*")
            if param.song:
                facts.append(f"**In a song file:** `{param.song}`.")
            facts.append(f"**Command line:** `{param.option}`.")
            out += ["", f"### {label(param)}", "", help_text(param, "rack"), "", " ".join(facts)]
    return "\n".join(out) + "\n"


def main() -> None:
    PAGE.write_text(render(), encoding="utf-8")
    print(f"wrote {PAGE.relative_to(PAGE.parents[2])}")


if __name__ == "__main__":
    main()
