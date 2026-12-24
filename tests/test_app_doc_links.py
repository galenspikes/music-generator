"""The instrument's links into the docs site land on a page, and a heading,
that exist.

The instrument is published at /app/ and the docs site at /docs/, so it links them as
../docs/: the public site's own docs there, the local docs under ./start-webapp. The docs
site is MkDocs; a heading's id is Python-Markdown's slug of its text.
"""
import re
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "webapp" / "frontend" / "src"
DOCS_SITE = "../docs/"
LINK = re.compile(r'"' + re.escape(DOCS_SITE) + r"([\w/-]*?)/?(?:#([\w-]+))?\"")


def slug(heading: str) -> str:
    """Python-Markdown's toc slugify, applied to a heading's plain text."""
    text = re.sub(r"[`*_]", "", heading)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def app_links() -> list[tuple[str, str, str | None]]:
    return [(path.name, page, anchor)
            for path in sorted(SRC.rglob("*.js*"))
            for page, anchor in LINK.findall(path.read_text())]


def test_the_syntax_links_go_to_the_docs_site():
    pages = {page for _, page, _ in app_links()}
    assert "reference/token-grammar" in pages
    for path in sorted(SRC.rglob("*.js*")):
        text = path.read_text()
        assert "blob/main/docs/" not in text, f"{path.name} links docs on GitHub"
        assert "github.io/music-generator" not in text, f"{path.name} links the public site, not its own"


def test_every_docs_link_lands_on_a_heading():
    for source, page, anchor in app_links():
        doc = REPO / "docs" / (f"{page}.md" if page else "index.md")
        assert doc.exists(), f"{source} links {page}, which isn't a doc"
        if anchor:
            headings = {slug(m) for m in re.findall(r"^#+\s+(.+?)\s*$", doc.read_text(), re.M)}
            assert anchor in headings, f"{source} links #{anchor}, not a heading in {doc.name}"
