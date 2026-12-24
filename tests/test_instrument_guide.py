# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""The guide to the web instrument says what the instrument does.

docs/how-to/use-the-web-instrument.md once listed four tabs when there were five, and
promised that a change plays by itself; a change makes a new take, and ▶ plays it."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs/how-to/use-the-web-instrument.md"


def test_the_guide_names_the_tabs_the_instrument_has():
    source = (ROOT / "webapp/frontend/src/TabBar.jsx").read_text(encoding="utf-8")
    tabs = [re.sub(r"^\W+", "", label) for label in re.findall(r'\["\w+", "([^"]+)"\]', source)]
    assert len(tabs) == 5  # guards the parsing
    across_the_top = re.search(r"Across the top: \*\*(.+?)\.\*\*", GUIDE.read_text(encoding="utf-8"))
    assert across_the_top.group(1).split(" · ") == tabs


def test_nothing_promises_that_a_change_plays_by_itself():
    promise = re.compile(r"(re-?)?plays? (instantly|automatically|by itself)|and it re-?plays|hear it instantly",
                         re.I)
    pages = [ROOT / "README.md", ROOT / "webapp/README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    said = [f"{page.relative_to(ROOT)}: {found.group(0)}" for page in pages
            for found in promise.finditer(" ".join(page.read_text(encoding="utf-8").split()))]
    assert said == []


EVERYTHING = ROOT / "docs/reference/everything-it-does.md"


def test_everything_it_does_has_every_tab_and_every_control():
    import sys
    sys.path.insert(0, str(ROOT / "webapp" / "backend"))
    from fastapi.testclient import TestClient

    import app

    page = EVERYTHING.read_text(encoding="utf-8")
    source = (ROOT / "webapp/frontend/src/TabBar.jsx").read_text(encoding="utf-8")
    tabs = [re.sub(r"^\W+", "", label) for label in re.findall(r'\["\w+", "([^"]+)"\]', source)]
    assert [tab for tab in tabs if f"\n## {tab}\n" not in page] == []
    params = TestClient(app.app).get("/api/schema").json()["params"]
    assert len(params) > 30  # guards the request
    flat = " ".join(page.split())
    groups = {p["group"] for p in params}
    assert [g for g in sorted(groups) if f"**{g}.**" not in flat] == []
    named = [p["name"] for p in params if f"**{p['name'].replace('_', ' ')}**" not in flat]
    assert named == []


def test_the_guides_name_controls_as_the_instrument_shows_them():
    """`**Group › name**` in a how-to guide, where Group is one of the Editor's, is a
    control in that group, spelled as its label reads. (`**Library › Songs**` is a folder.)"""
    from musicgen.web.param_schema import parameter_schema

    controls = {(p["group"], p["name"].replace("_", " ")) for p in parameter_schema()}
    controls.add(("Dynamics", "feel"))  # the feel buttons: a shortcut, not a setting
    groups = {group for group, _ in controls}
    named = {page.name: re.findall(r"\*\*(\w+) › ([^*]+)\*\*", page.read_text(encoding="utf-8"))
             for page in sorted((ROOT / "docs/how-to").glob("*.md"))}
    assert len(named[GUIDE.name]) >= 5  # guards the pattern
    wrong = [f"{page}: {g} › {n}" for page, found in named.items() for g, n in found
             if g in groups and (g, n) not in controls]
    assert wrong == []
