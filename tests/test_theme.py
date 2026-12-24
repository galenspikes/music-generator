"""One palette: webapp/shared/theme.css defines every color and the fonts, and every
page reads it (notes/design-notes/one-look-plan.md)."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
THEME = REPO / "webapp" / "shared" / "theme.css"
STYLESHEETS = [REPO / "webapp" / "frontend" / "src" / "styles.css",
               REPO / "site" / "style.css", REPO / "site" / "_chords.css"]
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(")


def test_the_fonts_the_theme_names_are_there():
    files = re.findall(r'url\("([^"]+)"\)', THEME.read_text())
    assert len(files) == 10
    assert [f for f in files if not (THEME.parent / f).is_file()] == []
    assert (THEME.parent / "fonts" / "OFL.txt").is_file()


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
    # The docs still do (Material loads Roboto by default); the plan's third PR moves them.
    pages = [REPO / "site/index.html", REPO / "site/chords.html", REPO / "webapp/frontend/index.html",
             REPO / "tools/chord_reference.py"]
    assert [p.name for p in pages if "fonts.googleapis" in p.read_text()] == []
