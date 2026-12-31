# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""What search engines and link previews get from each public page."""

import json
import os
import pathlib
import re
import struct
import subprocess
import sys

import pytest

from library.chord_recipes import CHORD_RECIPES

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://galenspikes.github.io/music-generator/"
PAGES = {  # address on the live site -> source
    "": "site/index.html",
    "chords.html": "site/chords.html",
    "live.html": "site/live.html",
    "app/": "webapp/frontend/index.html",
}
# Pages in site/ that aren't pages of their own, and why.
LEFT_OUT = {
    "site/chordbuilder/index.html": "sends the old chord builder's address on to the instrument",
    "site/404.html": "what GitHub Pages shows at any address that isn't there",
}
SITE_PAGES = [source for source in PAGES.values() if source.startswith("site/")]


def test_every_page_in_the_site_is_listed():
    """A page left off PAGES gets none of these checks, as live.html once didn't."""
    found = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "site").rglob("*.html"))
    assert [p for p in found if p not in PAGES.values() and p not in LEFT_OUT] == []
    assert [p for p in LEFT_OUT if p not in found] == []
    # Not in the sitemap, so not for search engines either.
    assert [p for p in LEFT_OUT if 'name="robots" content="noindex"' not in (ROOT / p).read_text()] == []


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


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    pytest.importorskip("mkdocs")  # CI's Python tests don't install it; the nightly's docs build runs it
    built = tmp_path_factory.mktemp("docs")
    run = subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-q", "-d", str(built)],
                         cwd=ROOT, capture_output=True, text=True, env={**os.environ, "NO_MKDOCS_2_WARNING": "1"})
    assert run.returncode == 0, run.stderr
    return built


def test_a_docs_page_shared_shows_its_title_and_a_picture(docs):
    """A link to the docs showed no picture wherever it was shared, where the site's show one."""
    pages = sorted(p for p in docs.rglob("*.html") if p.name != "404.html")  # Material's, not served
    assert len(pages) > 30
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert _meta(html, "og:title") == re.search(r"<title>(.+?)</title>", html).group(1), page
        assert _meta(html, "og:description") == _meta(html, "description")
        assert _meta(html, "og:url") == re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)
        # The home page's picture, which test_page_says_what_it_is measures
        assert _meta(html, "og:image") == _meta((ROOT / PAGES[""]).read_text(encoding="utf-8"), "og:image")
        assert (_meta(html, "og:image:width"), _meta(html, "og:image:height")) == ("1200", "630")
        assert _meta(html, "twitter:card") == "summary_large_image"


def test_every_docs_page_says_what_it_is_for(docs):
    """Every docs page gave the docs' one description, in search results and shared links."""
    tracked = subprocess.run(["git", "ls-files", "docs/*.md"], cwd=ROOT, check=True,
                             capture_output=True, text=True).stdout.split()
    said = {}
    for source in tracked:  # what's published; a local docs/sources/ is ignored
        page = docs / source.removeprefix("docs/").removesuffix(".md").removesuffix("index") / "index.html"
        said[source] = _meta(page.read_text(encoding="utf-8"), "description")
    assert len(said) > 30
    assert [source for source, text in said.items() if len(text) > 160] == []  # longer is cut off
    assert [source for source, text in said.items() if list(said.values()).count(text) > 1] == []


def test_make_pictures_retakes_every_preview():
    """A preview nothing retakes goes out of date unseen, as the instrument's once did."""
    previews = sorted(p.name for p in (ROOT / "site/assets/previews").glob("*.png"))
    script = (ROOT / "webapp/e2e/pictures.mjs").read_text(encoding="utf-8")
    assert previews and [p for p in previews if f"${{PREVIEWS}}{p}" not in script] == []


@pytest.mark.parametrize("source", [*SITE_PAGES, "site/404.html", "mkdocs.yml"])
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


@pytest.mark.parametrize("page", [*SITE_PAGES, "site/404.html"])
def test_page_links_to_and_plays_files_that_exist(page):
    # 404.html's <base> is where its links start from, not a file it needs
    html = re.sub(r"<base [^>]*>", "", (ROOT / page).read_text(encoding="utf-8"))
    # chords.html#maj7 and the like are the page's own business; visits.js, build.js,
    # theme.css and icon.svg are put there by pages.yml (test_serve_layout.py)
    # app/ and docs/ are built beside it (pages.yml); the docs are checked below
    local = {ref.split("#")[0] for ref in re.findall(r'(?:href|src|data-midi)="(?!https?:|#|app/|docs/)([^"{]+)"', html)}
    beside = {"visits.js", "build.js", "theme.css", "icon.svg"}
    assert [ref for ref in sorted(local - beside) if not (ROOT / "site" / ref).is_file()] == []
    docs = set(re.findall(r'href="docs/([^"#]*)', html))
    assert BASE + "docs/" not in html and BASE + "app/" not in html  # the local site opens its own
    missing = [d for d in sorted(docs) if d and not any(
        (ROOT / "docs" / source).is_file() for source in (f"{d.rstrip('/')}.md", f"{d}index.md"))]
    assert missing == []


def test_the_home_page_counts_right():
    page = (ROOT / "site/index.html").read_text(encoding="utf-8")
    grooves = json.loads((ROOT / "library/percussion_library.json").read_text(encoding="utf-8"))["groups"]
    assert f"{len(CHORD_RECIPES)} kinds of chord" in page
    assert f"one of {len(grooves)} grooves" in page


def test_the_sitemap_lists_every_page():
    listed = re.findall(r"<loc>(.+?)</loc>", (ROOT / "site/sitemap.xml").read_text())
    assert sorted(listed) == sorted(BASE + address for address in PAGES)
