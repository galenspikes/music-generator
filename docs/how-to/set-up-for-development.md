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
running the tests.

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

## 3. Conventions worth knowing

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
- **Commit hygiene.** One logical change per commit; commit/push only when asked.

## 4. Linting notes

Ruff is configured for high-signal rules (pyflakes + the pycodestyle error
classes) in `pyproject.toml`. Line length (`E501`) is intentionally not enforced.
There are no per-file exemptions. The import-structure rules (no cycles, front
ends on top) are tests, not lint: see `tests/test_architecture.py`.
