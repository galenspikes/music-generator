# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""What the public reads is written for them: no notes about how a page was researched.

The docs once carried a forensic record of the project's origins (a private record, "AI
fingerprints", paraphrased sessions) and instructions to whoever wrote next. Plans and
working notes are kept out of the repository."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# "Stasis and function" is the author's essay, waiting for their rewrite:
# take it out of this list when that's done.
WAITING = {"stasis-and-function.md"}
PAGES = [ROOT / "README.md", ROOT / "webapp/README.md",
         *(p for p in sorted((ROOT / "docs").rglob("*.md"))
           if "sources" not in p.parts and p.name not in WAITING)]
WORKING_NOTES = re.compile(
    r"privately outside|AI-assistance|fingerprints|spatelier|paraphrased|Honesty rule"
    r"|\(be honest|Provenance note|what to use externally", re.I)


def test_public_pages_hold_no_working_notes():
    found = [f"{page.relative_to(ROOT)}: {hit.group(0)}" for page in PAGES
             for hit in WORKING_NOTES.finditer(" ".join(page.read_text(encoding="utf-8").split()))]
    assert found == []


# What was removed is gone from the pages for people using it: the fugue and process modes
# (July 2026), the progression-only PWA, and ChordBuilder as an app of its own (December
# 2026). webapp/README.md is for developers, and names the code that still handles them.
GONE = re.compile(r"\b(?:PWAs?|ChordBuilder|fugue generators|with fugal transforms|process mode)\b", re.I)


def test_the_docs_dont_describe_what_was_removed():
    found = [f"{page.relative_to(ROOT)}: {hit.group(0)}" for page in PAGES
             if page.name != "README.md" or page.parent == ROOT
             for hit in GONE.finditer(" ".join(page.read_text(encoding="utf-8").split()))]
    assert found == []


# Notes to ourselves that once sat on public pages: plans, instructions to whoever edits the
# file next, and the engine's internals in a footer. How the generated pages are made is in
# "Set up for development"; a generated page says so in an HTML comment, which no one sees.
NOTES_TO_SELF = re.compile(r"stretch goal|\(planned\)|the docs plan|do not hand-edit"
                           r"|regenerate when|in-process seam ·|<b>make chords</b>", re.I)
SEEN = [*PAGES, ROOT / "site/chords.html", ROOT / "webapp/frontend/src/Footer.jsx"]


def test_public_pages_hold_no_notes_to_ourselves():
    found = [f"{page.relative_to(ROOT)}: {hit.group(0)}" for page in SEEN
             for hit in NOTES_TO_SELF.finditer(" ".join(page.read_text(encoding="utf-8").split()))]
    assert found == []


def test_the_front_pages_open_in_plain_words():
    # "Token DSL" is for the reference pages.
    docs_home = (ROOT / "docs/index.md").read_text(encoding="utf-8")
    readme_opening = (ROOT / "README.md").read_text(encoding="utf-8").split("\n\n")[1]
    assert "token DSL" not in docs_home and "token DSL" not in readme_opening


def test_a_flam_is_told_as_it_plays():
    """The drum how-to put a flam's grace note just before the hit; the engine plays a softer
    second hit after it (tests/test_midiout.py)."""
    found = [f"{page.relative_to(ROOT)}: {line.strip()}" for page in PAGES
             for line in page.read_text(encoding="utf-8").splitlines()
             if "flam" in line and re.search(r"\bbefore\b", line)]
    assert found == []


def test_the_adr_template_is_not_a_decision():
    assert not list((ROOT / "docs/explanation/decisions").glob("0000-*"))


def test_headings_use_a_musicians_words():
    # "DRY" once titled a section of the arrangement guide; "Dry, complete facts" is fine.
    found = [f"{page.relative_to(ROOT)}: {line}" for page in PAGES
             for line in page.read_text(encoding="utf-8").splitlines()
             if line.startswith("#") and re.search(r"\bDRY\b", line)]
    assert found == []


# Plans, notes, the work queue and the agent's rules and skills live in a private repository
# cloned as .claude/, which this one ignores. Nothing public is kept there, or points there.
PRIVATE = re.compile(r"design-notes|\.claude/\w|beta/leadsheet|CLAUDE\.md|roadmap|queue\.md")


def test_nothing_public_points_into_the_private_workshop():
    import subprocess
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.splitlines()
    assert not [f for f in tracked if f.startswith((".claude/", "notes/", "beta/")) or f == "CLAUDE.md"]
    found = []
    for name in tracked:
        path = ROOT / name
        if name in ("tests/test_public_docs.py", ".gitignore") or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found += [f"{name}: {hit.group(0)}" for hit in PRIVATE.finditer(text)]
    assert found == []


README = ROOT / "README.md"


def test_the_readme_opens_with_the_instrument():
    # It opened like a code report: the engine's internals, the name's history and a table of
    # modules, with the way to play it after the table and no picture.
    opening = README.read_text(encoding="utf-8").split("\n## ")[0]
    assert "](https://galenspikes.github.io/music-generator/app/)" in opening
    assert "](site/assets/previews/app.png)" in opening


def test_the_readmes_tree_is_the_top_folders_all_of_them():
    # It listed the engine's modules, and left out six and the songs it has; the module map is
    # docs/explanation/architecture.md, and the tree only names what's at the top.
    import subprocess
    tree = README.read_text(encoding="utf-8").split("## Project structure")[1].split("```")[1]
    lines = [line for line in tree.splitlines()[2:] if line.strip()]
    assert all(re.match(r"  \S", line) for line in lines), "only what's at the top"
    named = {line.split()[0].rstrip("/") for line in lines}
    assert [name for name in named if not (ROOT / name).exists()] == []
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.splitlines()
    folders = {path.split("/")[0] for path in tracked if "/" in path and not path.startswith(".")}
    assert sorted(folders - named) == []
