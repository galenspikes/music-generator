"""./start-webapp and the browser tests serve the site the way GitHub Pages lays it out.

Both run webapp/serve.mjs. Its mounts have to match what .github/workflows/pages.yml
copies where, or what you try locally isn't what gets published. The docs (/docs/,
built by MkDocs) are the one difference, on purpose: the app's Docs tab reads the same
pages from inside the engine. Only their pictures are served at /docs/, where the docs
site publishes them, for the Docs tab."""

import posixpath
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def published() -> dict[str, str]:
    """URL path -> repository path, from the cp lines that assemble _public/."""
    workflow = (REPO / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    layout = {}
    for source, target in re.findall(r"^\s*cp (?:-r )?(\S+) (_public/\S*)$", workflow, re.M):
        source = source.removesuffix("/.")
        url = "/" + target.removeprefix("_public/")
        if not Path(source).suffix:               # a folder: everything under the URL
            url = url.rstrip("/") + "/"
        else:                                     # one file, copied into the folder
            url = url + Path(source).name
        layout[url] = source
    return layout


def served() -> dict[str, str]:
    """URL path -> repository path, from serve.mjs's mounts and single files."""
    script = (REPO / "webapp/serve.mjs").read_text(encoding="utf-8")
    entries = re.findall(r'^\s*"(/[^"]*)": path\.join\(webapp, ([^)]*)\)', script, re.M)
    return {url: posixpath.normpath(posixpath.join("webapp", *re.findall(r'"([^"]+)"', parts)))
            for url, parts in entries}


def test_the_local_site_is_laid_out_as_pages_publishes_it():
    assert served() == published()


def test_the_layout_is_read_from_both_files():
    # Guards the parsing above: a pattern that stopped matching would compare {} == {}.
    assert set(published()) == {"/", "/visits.js", "/build.js", "/theme.css", "/fonts/", "/app/"}
