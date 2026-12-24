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
