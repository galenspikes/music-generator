# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""What search engines and link previews get from each public page."""

import pathlib
import re
import struct

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://galenspikes.github.io/music-generator/"
PAGES = {  # address on the live site -> source
    "": "site/index.html",
    "chords.html": "site/chords.html",
    "app/": "webapp/frontend/index.html",
    "chordbuilder/": "webapp/chords-frontend/index.html",
}


def _meta(html, key):
    found = re.findall(rf'<meta (?:name|property)="{key}" content="([^"]+)"', html)
    assert len(found) == 1, f"{key}: {found}"
    return found[0]


@pytest.mark.parametrize("address", PAGES)
def test_page_says_what_it_is(address):
    html = (ROOT / PAGES[address]).read_text(encoding="utf-8")
    title = re.search(r"<title>(.+?)</title>", html).group(1)
    assert len(title) <= 70 and len(_meta(html, "description")) <= 160  # longer is cut off
    assert _meta(html, "og:title") == title
    assert _meta(html, "og:description") == _meta(html, "description")
    assert _meta(html, "og:url") == BASE + address
    assert f'<link rel="canonical" href="{BASE}{address}" />' in html
    assert re.search(r"<h1[^>]*>", html), "no text to read before the scripts run"

    picture = ROOT / "site" / _meta(html, "og:image").removeprefix(BASE)
    size = struct.unpack(">II", picture.read_bytes()[16:24])
    assert size == (1200, 630)


@pytest.mark.parametrize("source", ["site/index.html", "site/chords.html", "mkdocs.yml"])
def test_page_counts_visits_and_says_so(source):
    """The apps take both from visits.js; the static pages have their own copy."""
    script = (ROOT / "webapp/shared/visits.js").read_text(encoding="utf-8")
    said = re.search(r"WHAT_IS_COUNTED =\n(.+?);", script, re.S).group(1)
    tell_me = re.search(r'TELL_ME_URL =\n\s+"(.+?)"', script).group(1)
    page = " ".join((ROOT / source).read_text(encoding="utf-8").split())
    assert "".join(re.findall(r'"(.*?)"', said)) in page
    assert tell_me in page
    assert "visits.js" in page
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert "cp webapp/shared/visits.js _public/" in workflow


def test_the_sitemap_lists_every_page():
    listed = re.findall(r"<loc>(.+?)</loc>", (ROOT / "site/sitemap.xml").read_text())
    assert sorted(listed) == sorted(BASE + address for address in PAGES)
