# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The instrument's controls page is written from the engine's settings, and says what
the instrument shows: its groups in their order, and where it starts."""

import re
from pathlib import Path

from tools import instrument_reference

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "webapp" / "frontend" / "src"


def test_the_controls_page_is_up_to_date():
    assert instrument_reference.PAGE.read_text(encoding="utf-8") == instrument_reference.render(), (
        "docs/reference/instrument-controls.md is out of date: run `make controls`"
    )


def test_the_page_lists_the_groups_in_the_order_the_editor_shows_them():
    source = (FRONTEND / "EditorRack.jsx").read_text(encoding="utf-8")
    block = re.search(r"const GROUP_ORDER = \[(.*?)\];", source, re.S).group(1)
    assert instrument_reference.GROUPS == re.findall(r'"([^"]+)"', block)


def test_the_page_starts_where_the_instrument_starts():
    source = (FRONTEND / "hooks" / "usePatch.js").read_text(encoding="utf-8")
    seed = int(re.search(r"const FIRST_SEED = (\d+);", source).group(1))
    assert instrument_reference.INSTRUMENT_STARTS == {"seed": seed}


def test_the_page_has_every_control_the_instrument_shows():
    from musicgen.web.param_schema import parameter_schema

    assert [instrument_reference.label(s) for s in instrument_reference.controls()] == [
        p["name"].replace("_", " ") for p in parameter_schema()]


def test_every_control_has_its_own_heading():
    page = instrument_reference.PAGE.read_text(encoding="utf-8")
    headings = re.findall(r"^### (.+)$", page, re.M)
    assert sorted(headings) == sorted(
        ["feel"] + [instrument_reference.label(s) for s in instrument_reference.controls()])


def test_the_feel_buttons_are_where_the_page_says():
    rack = (ROOT / "webapp/frontend/src/EditorRack.jsx").read_text(encoding="utf-8")
    assert f'p.name === "{instrument_reference.FEEL_BEFORE}" && <FeelRow' in rack
