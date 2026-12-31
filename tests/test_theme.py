"""One palette: webapp/shared/theme.css defines every color and the fonts, and every
page reads it, the docs included."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
THEME = REPO / "webapp" / "shared" / "theme.css"
STYLESHEETS = [REPO / "webapp" / "frontend" / "src" / "styles.css",
               REPO / "site" / "style.css", REPO / "site" / "_chords.css"]
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(")


def test_the_fonts_the_theme_names_are_there():
    files = re.findall(r'url\("([^"]+)"\)', THEME.read_text())
    assert len([f for f in files if "ibm-plex" in f]) == 10
    assert [f for f in files if not (THEME.parent / f).is_file()] == []
    assert (THEME.parent / "fonts" / "OFL.txt").is_file()


def test_every_symbol_people_read_comes_with_the_pages():
    """Plex or the symbol files have every character the instrument, the site, the docs
    and the engine's messages show, so none is left to a system's own fonts."""
    pytest.importorskip("fontTools")
    from tools import symbol_font

    missing = {ch: files[:3] for ch, files in symbol_font.missing().items()}
    assert missing == {}, "run: venv/bin/python tools/symbol_font.py"


def test_the_theme_says_which_symbols_each_file_has():
    pytest.importorskip("fontTools")
    from tools import symbol_font

    faces = re.findall(r'"Capricorn Symbols(?: Mono)?".*?url\("fonts/([^"]+)"\).*?unicode-range: ([^;]+);',
                       THEME.read_text())
    assert faces, "theme.css has no symbol faces"
    for name, claimed in faces:
        codes = set()
        for part in claimed.split(", "):
            low, _, high = part.removeprefix("U+").partition("-")
            codes |= set(range(int(low, 16), int(high or low, 16) + 1))
        assert codes == symbol_font.cmap(THEME.parent / "fonts" / name), name
    for stack, family in (("--sans", "Capricorn Symbols"), ("--mono", "Capricorn Symbols Mono"),
                          ("--serif", "Capricorn Symbols")):
        assert re.search(stack + r': "IBM Plex \w+", "' + family + '",', THEME.read_text()), stack


def test_no_other_stylesheet_defines_a_color():
    """A page's stylesheet may give a color a role (--accent: var(--amber)), no more."""
    found = []
    for sheet in STYLESHEETS:
        for n, line in enumerate(sheet.read_text().splitlines(), 1):
            for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+)", line):
                if COLOR.search(value):
                    found.append(f"{sheet.relative_to(REPO)}:{n} {name}: {value.strip()}")
    assert found == []


def test_every_page_reads_the_theme():
    assert 'import "@shared/theme.css";' in (REPO / "webapp/frontend/src/main.jsx").read_text()
    for page in ("site/index.html", "site/chordbuilder/index.html"):
        assert re.search(r'<link rel="stylesheet" href="(\.\./)?theme\.css" />', (REPO / page).read_text()), page
    assert "--amber: #ffb44d;" in (REPO / "site/chords.html").read_text()  # written in by make chords


def test_no_page_fetches_fonts_from_elsewhere():
    pages = [REPO / "site/index.html", REPO / "site/chords.html", REPO / "webapp/frontend/index.html",
             REPO / "tools/chord_reference.py", REPO / "mkdocs.yml"]
    assert [p.name for p in pages if "fonts.googleapis" in p.read_text()] == []



def test_the_icon_wears_the_theme():
    """A browser's icon can't read the stylesheet: its colours are written in, the theme's own."""
    icon, theme = (THEME.parent / "icon.svg").read_text(), THEME.read_text()
    assert [name for name in ("--rack", "--amber")
            if re.search(rf"{name}:\s*(#[0-9a-fA-F]{{6}});", theme)[1] not in icon] == []

def test_the_docs_wear_the_theme():
    """Dark only, the theme's fonts rather than Google's, and the theme read from its one file."""
    config = (REPO / "mkdocs.yml").read_text()
    assert re.search(r"palette:\n\s+scheme: slate\n", config)  # one scheme, no light one or toggle
    assert "scheme: default" not in config and "toggle:" not in config
    assert re.search(r"\n  font: false\n", config)  # Material fetches Roboto unless told not to
    assert "  - tools/mkdocs_theme.py" in config
    assert "  - assets/capricorn/theme.css\n  - stylesheets/capricorn.css" in config
    # The repository box asked GitHub for its counts on every visit.
    assert "repo_url" not in config


def test_the_docs_build_gets_the_theme_and_its_fonts(tmp_path):
    pytest.importorskip("mkdocs")  # CI's Python tests don't install it; the nightly's docs build runs it
    built = subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-q", "-d", str(tmp_path)],
                           cwd=REPO, capture_output=True, text=True, env={**os.environ, "NO_MKDOCS_2_WARNING": "1"})
    assert built.returncode == 0, built.stderr
    assert (tmp_path / "assets/capricorn/theme.css").read_text() == THEME.read_text()
    fonts = re.findall(r'url\("(fonts/[^"]+)"\)', THEME.read_text())
    assert [f for f in fonts if not (tmp_path / "assets/capricorn" / f).is_file()] == []
    page = (tmp_path / "index.html").read_text()
    assert "assets/capricorn/theme.css" in page and "stylesheets/capricorn.css" in page
    assert "fonts.googleapis" not in page
    # The amber diamond every page has for its icon, not Material's.
    assert (tmp_path / "assets/capricorn/icon.svg").read_bytes() == (THEME.parent / "icon.svg").read_bytes()
    assert '<link rel="icon" href="assets/capricorn/icon.svg">' in page


# Every page's own files: what's written in them is a theme name, not a color.
PAGE_FILES = sorted(
    p for p in (*REPO.glob("webapp/frontend/src/**/*"), *REPO.glob("webapp/shared/**/*"),
                *REPO.glob("site/*"), *REPO.glob("site/chordbuilder/*"), *REPO.glob("docs/stylesheets/*"),
                REPO / "webapp/frontend/index.html", REPO / "tools/chord_reference.py")
    if p.suffix in {".css", ".js", ".mjs", ".jsx", ".html", ".py"} and p != THEME
    and p.name != "chords.html")  # made by make chords, from the files here
# A color: #rgb to #rrggbbaa, or rgb()/hsl(). Not `this.#add(` (a private method) or
# `&#8617;` (a character), which look like one.
IN_PLACE = re.compile(r"(?<![&\w.])#[0-9a-fA-F]{3,8}\b(?![\w(])|\b(?:rgba?|hsla?)\([^)]*\)")
# Black and white at some opacity, for shadows and highlights, are allowed.
BLACK_OR_WHITE = re.compile(r"#(?:f{3}|f{6}|0{3}|0{6})|rgba?\(\s*(?:0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255)\s*[,)].*",
                            re.IGNORECASE)
THEME_COLOR = re.compile(r'<meta name="theme-color" content="([^"]*)"')


def test_the_page_files_are_found():
    names = {p.relative_to(REPO).as_posix() for p in PAGE_FILES}
    assert {"webapp/frontend/src/styles.css", "webapp/frontend/src/EditorRack.jsx", "site/style.css",
            "site/_chords.css", "webapp/shared/browser-engine/install.js",
            "docs/stylesheets/capricorn.css"} <= names


def test_no_color_is_written_in_place():
    """A color on a page is a name from the theme (--amber, or color-mix() of one)."""
    found = []
    for path in PAGE_FILES:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if THEME_COLOR.search(line):
                continue  # a <meta> can't read the stylesheet: the next test checks it
            for color in IN_PLACE.findall(line):
                if not BLACK_OR_WHITE.fullmatch(color.strip()):
                    found.append(f"{path.relative_to(REPO)}:{n} {color}")
    assert found == []


def test_a_color_written_in_place_is_found():
    for line in ("color: #ff8f8f;", "background: rgba(255, 107, 107, 0.1);", "c = '#a98cff'",
                 "border: 1px solid #444;", "fill: hsl(30, 50%, 50%)"):
        assert IN_PLACE.search(line), line
    for line in ("this.#add(left, right)", "&#8617;</a>", "box-shadow: 0 0 4px rgba(0,0,0,0.5)",
                 "color: #fff;", "color: var(--error-text);", 'href="#home"'):
        assert not [c for c in IN_PLACE.findall(line) if not BLACK_OR_WHITE.fullmatch(c)], line


def test_the_browser_bar_takes_the_racks_color():
    rack = re.search(r"--rack:\s*(#[0-9a-f]{6});", THEME.read_text())[1]
    for page in ("site/index.html", "site/chords.html"):
        assert THEME_COLOR.findall((REPO / page).read_text()) == [rack], page


def test_each_editor_module_has_its_color_in_the_theme():
    rack = (REPO / "webapp/frontend/src/EditorRack.jsx").read_text()
    modules = re.search(r"GROUP_ORDER = \[([^\]]*)\]", rack)[1]
    names = [m.lower() for m in re.findall(r'"(\w+)"', modules)]
    theme = THEME.read_text()
    assert [n for n in names if f"--module-{n}:" not in theme] == []
