---
paths:
  - "site/**"
  - "docs/**"
  - "README.md"
  - "mkdocs.yml"
---

# What the public reads: the site, the docs, the README

**Who it's for:** two people at once. One wants to have fun and leaves if it looks like
homework. The other is technical and wants all of it. Neither should have to wade through
the other's page.

**How it's laid out**
- **The front page is for fun, and the depth is one step further in.** A heading, two
  sentences at most and something to play; then "Go deeper" with the why, the notation and
  the links. Never in the way, never missing.
- **Tell it as the story it is:** home, leaving it, coming back
  (`docs/explanation/stasis-and-function.md`). One idea at a time.
- **Hear it before reading about it.** Something plays without scrolling far. Commands,
  flags and tokens belong under "Go deeper" and in the docs.
- **Say why it's there, not only what it does.** An interrupter is worth reading about
  because a groove wants to keep going.
- **Everything it does is written down somewhere a visitor can reach.** The front page has
  only what the story needs; a new feature goes there only if it's part of it.
- It looks like the instrument: the colors in `webapp/shared/theme.css`.

**What it says**
- **Only what's true in the public app today.** Do it there before writing it; the engine
  being able to isn't enough. (The page once promised a chord "for an hour"; the app stops
  at ten minutes.)
- A number on the front page has a test that counts it (`tests/test_site_pages.py`).
- Plain words, for a musician. "Token DSL" is for the reference pages.

**When a page changes**
- The music on the home page is made by `make story` (`tools/render_story.py`). Changing
  how it sounds is the user's decision.
- Retake the picture other sites show for it (`site/assets/previews/`, 1200 by 630).
- A new page needs its title, description, sitemap entry and visit counting, and a line in
  `PAGES` in `tests/test_site_pages.py`, which checks them.
- `site/chords.html` is generated: change `tools/chord_reference.py` and run `make chords`.
