---
paths:
  - "musicgen/**"
  - "library/**"
  - "songs/**"
  - "tools/**"
  - "tests/**"
  - "music_generator.py"
  - "render.py"
  - "webapp/backend/**"
---

# Engine and token language

- **Layers** (`docs/explanation/architecture.md`, enforced by `tests/test_architecture.py`):
  a module imports only modules below it, `musicgen` imports nothing outside itself, and
  nothing imports `music_generator` or `render`. Import a name from the module that
  defines it.
- **One definition each.** A setting lives in `musicgen/settings.py`; the CLI flag, the
  web control and the song-file setting are made from it. The home sound lives in
  `musicgen/ground.py`.
- **Bad input.** A number out of range moves to the nearest limit with a warning, never
  an error and never silently. An unknown name, or something that isn't a number, is a
  one-line error that names it and suggests the nearest (`musicgen/suggest.py`).
- **Token parsers** (`chord_tokens.py`, `percussion/tokens.py`, `melody.py`): run
  `tests/test_chord_tokens.py`, `tests/test_percussion_tokens.py` and `tests/test_melody.py`
  around every edit. A grammar change updates `docs/reference/token-grammar.md` in the same PR.
- **The same seed gives the same music.** An extra or reordered random draw changes every
  take after it, so it counts as a change of sound.
- **It also runs in the browser,** under Pyodide: pure Python, or packages Pyodide ships.
  The browser build bundles only files git knows about, so `git add` a new module before
  building. A new API endpoint that isn't a GET must be listed in `tests/test_inproc.py`.
- Commands in the docs are run by `tests/test_documented_commands.py`.
