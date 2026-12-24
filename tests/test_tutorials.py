# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Tutorial 1 says what its browser test does.

webapp/e2e/tutorial-1.mjs takes the tutorial's steps in the instrument, and
tests/tutorial.spec.mjs checks that each makes the home page's music for its stop. These
check that the page tells the reader to do the same: every value the steps set is on the
page, every home page stop it links to exists, and its pictures are the ones the picture
script takes (make pictures)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs/tutorials/instrument-1-leave-home.md"
STEPS = ROOT / "webapp/e2e/tutorial-1.mjs"


def _values() -> list[str]:
    steps = STEPS.read_text(encoding="utf-8")
    steps = steps[steps.index("export const STEPS"):]
    found = re.findall(r'(?:fill|selectOption)\("([^"]+)"\)', steps)
    found += re.findall(r'await type\(.*, "([^"]+)"\);', steps)  # the text typed
    found += re.findall(r'name: "([^"]+)", exact: true', steps)
    found += re.findall(r'knob\(page, "[^"]+", ([\d.]+)\)', steps)
    found += [m for group in re.findall(r"for \(const motif of \[([^\]]+)\]", steps)
              for m in re.findall(r'"([^"]+)"', group)]
    return found


def test_the_page_sets_what_the_tested_steps_set():
    values = _values()
    assert len(values) >= 12  # guards the parsing
    page = PAGE.read_text(encoding="utf-8")
    shown = set(re.findall(r"\*\*([^*]+)\*\*", page))
    shown |= {line.strip() for block in re.findall(r"```text\n(.*?)```", page, re.S)
              for line in block.splitlines()}
    assert [v for v in values if v not in shown] == []


def test_the_stops_it_links_to_are_on_the_home_page():
    home = (ROOT / "site/index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', home))
    linked = re.findall(r"github\.io/music-generator/#([\w-]+)", PAGE.read_text(encoding="utf-8"))
    assert len(linked) == 5
    assert [a for a in linked if a not in ids] == []


def test_its_pictures_are_the_ones_the_script_takes():
    script = (ROOT / "webapp/e2e/pictures.mjs").read_text(encoding="utf-8")
    taken = {f"leave-home-{name}.png" for name in re.findall(r'"(\d-[\w-]+)"\)', script)}
    shown = set(re.findall(r"\]\(pictures/([^)]+)\)", PAGE.read_text(encoding="utf-8")))
    on_disk = {p.name for p in (ROOT / "docs/tutorials/pictures").glob("*.png")}
    assert taken == shown == on_disk


def test_every_picture_is_of_a_settled_screen():
    # A picture taken mid-fade, mid-hover or before the take is in comes out different
    # on every retake: each goes through picture(), which settles the screen first.
    script = (ROOT / "webapp/e2e/pictures.mjs").read_text(encoding="utf-8")
    assert script.count(".screenshot(") == 1
    assert 'screenshot({ path, animations: "disabled" })' in script
