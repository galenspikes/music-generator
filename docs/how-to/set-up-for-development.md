---
description: How to get the code running on your own machine, run the tests, and see how a change reaches the public site.
---

# Set up for development

*How to get a working dev environment, run the tests, and lint before you commit.*

## 1. Create the environment

```bash
make install
```

This creates a virtualenv at `./venv` and installs both the runtime
(`requirements.txt`) and dev (`requirements-dev.txt`) dependencies. Equivalent
to doing it by hand:

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt -r requirements-dev.txt
```

Audio rendering additionally needs FluidSynth and ffmpeg (`brew install
fluidsynth ffmpeg` on macOS). They aren't required for generating MIDI or
running the tests. The docs site needs MkDocs
(`venv/bin/pip install -r requirements-docs.txt`); without it `./start-webapp` serves
everything but the docs. Sending a take to a MIDI port (`--port`) needs python-rtmidi
(`venv/bin/pip install -r requirements-live.txt`); its tests skip the one check on a real
port without it.

## 2. The dev loop

```bash
make test      # pytest — the safety net for every render mode + the token DSL
make lint      # ruff check (config lives in pyproject.toml)
make format    # apply ruff's safe autofixes
make check     # lint + test together — run this before committing
```

Run `make help` to list every target.

The web apps have their own browser tests (Playwright, in `webapp/e2e/`); see
[webapp/README.md](https://github.com/galenspikes/music-generator/blob/main/webapp/README.md#browser-tests)
for how to run them. Run them after any frontend change.

## 3. How a change reaches the public site

Development happens locally. `./start-webapp` builds the instrument and these docs and
serves them with the home page, laid out as the public site is: the home page at
http://localhost:8753/, the instrument at `/app/`, the docs at `/docs/`. Its footers say
**Development build**. Run it again after an edit; it rebuilds whatever changed. Or run
`./start-webapp --watch`: it stays in the terminal and rebuilds on every save, so reloading
the page is enough. Ctrl-C stops watching; the server keeps running.

The public site is a **nightly build** of `main`. Pushing to `main` does not publish it.
Once a day `.github/workflows/pages.yml` checks whether `main` has changed since the
build that is live, runs the full CI suite on it, and publishes only if every check passes.
A failed run leaves the previous build in place. The footers of the public site name the
build they come from, for example *Nightly build · 24 Dec 2026 · 16ebbe1*. To publish `main`
sooner, run the workflow by hand from the repository's Actions tab; the checks still run
first.

## 4. Conventions worth knowing

- **Parser changes require test verification.** Never change a parser without running the
  token tests (`tests/test_chord_tokens.py`, `tests/test_percussion_tokens.py`,
  `tests/test_melody.py`), and update
  [../reference/token-grammar.md](../reference/token-grammar.md) if the grammar
  changes.
- **Keep the layering intact.** Modules import only layers below them, with
  no cycles, and nothing imports a front end (`music_generator`,
  `generator_api`, the web backend). `tests/test_architecture.py` enforces
  this. See [../explanation/architecture.md](../explanation/architecture.md).
- **Tests are the contract.** `tests/test_integration.py` renders every mode
  end-to-end; keep it green through refactors.
- **A docs page says what it's for.** Each page under `docs/` opens with its own
  `description:`, at most 160 characters, which search results and shared links show
  under its title. `tests/test_site_pages.py` fails while one is missing or repeats another.
- **Commit hygiene.** One logical change per commit; commit/push only when asked.

## 5. Pages made from the code

- **Chord recipes.** `library/chord_recipes.py` is the one catalogue, with the families
  it is shown in (`FAMILIES`). `make chords`
  (`tools/chord_reference.py`) writes the [chord recipe reference](../reference/chord-recipes.md)
  and `site/chords.html` from it; the instrument reads it live. Change the catalogue or
  the tool and run `make chords`; never edit the generated files.
- **Instrument controls.** `make controls` (`tools/instrument_reference.py`) writes
  [The instrument's controls](../reference/instrument-controls.md) from the engine's settings
  (`musicgen/settings.py`). Run it when a setting changes; `tests/test_instrument_reference.py`
  fails while the page is out of date.
- **CLI flags.** The [CLI reference](../reference/cli-reference.md) is copied from
  `music_generator.py --help`. Update it when a setting changes; `tests/test_settings.py`
  fails while it is out of date.
- **Percussion letters.** The [letter map](../reference/percussion-letters.md) is written
  by hand from `library/percussion_library.json`. Update it when the drum map changes.
- **Pictures.** `make pictures` retakes the pictures in
  [Leave home](../tutorials/instrument-1-leave-home.md) and the how-to guides from the
  instrument's build (`webapp/e2e/pictures.mjs`), taking the same steps as their browser
  tests (`webapp/e2e/tutorial-1.mjs`, `webapp/e2e/guides.mjs`), and the pictures a link
  shows on other sites (`site/assets/previews/`): the instrument's, and the home page's,
  which the docs and the site's other pages show too. Run it when the instrument or the
  home page changes how it looks.
- **Design decisions.** A new [ADR](../explanation/decisions/index.md) follows the
  sections of the ones already there, and takes the next number.

## 6. Linting notes

Ruff is configured for high-signal rules (pyflakes + the pycodestyle error
classes) in `pyproject.toml`. Line length (`E501`) is intentionally not enforced.
There are no per-file exemptions. The import-structure rules (no cycles, front
ends on top) are tests, not lint: see `tests/test_architecture.py`.
