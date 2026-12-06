# music-generator — agent orientation

A Python MIDI generator: a token DSL for chords/percussion → harmony + voices +
percussion → MIDI, optionally rendered to audio via FluidSynth. Two render
paths: looping ostinato grooves (`--keys …`) and multi-section arrangements (YAML
song files, `--song`). The fugue/process modes and `cook_song.py` were removed in
#30 (July 2026). The main surface is the web instrument (`./start-webapp`, React +
FastAPI in `webapp/`). The public deploy is the **browser build** on GitHub Pages
(`/app/`, `/chordbuilder/`): the same `app.py` runs under Pyodide in a Web Worker
(`webapp/shared/browser-engine/`, `webapp/backend/inproc.py`), published by
`pages.yml` on every push to `main`. Anything the engine imports must stay
pure-Python or ship with Pyodide; the CI `browser-build` job checks this.

## Start here — read these docs before working
The docs follow the [Diátaxis](https://diataxis.fr/) layout; **`docs/index.md`** is
the map. Key entry points:
- **`docs/explanation/architecture.md`** — module map, dependency layering, data
  flow. *(Read first to know where code lives.)*
- **`docs/design-notes/refactor-plan.md`** — the active code-health plan (monolith
  breakup + hardening), tiered, with status. **Check this before refactoring.**
- **`docs/reference/token-grammar.md`** — the chord/percussion/melody mini-languages
  (the project's core asset). Read before touching any parser.
- **`docs/design-notes/roadmap-phase2.md`** — feature roadmap (arrangement,
  melody/lead, mix).
- Design notes live in `docs/design-notes/` (arrangement, melody-primitive,
  leadsheet-import). Worked songs: `songs/*.yml`, `docs/reference/charts.md`.

## Dev workflow
- Env: `python3 -m venv venv && venv/bin/pip install -r requirements.txt`
  (dev: `requirements-dev.txt`). Audio needs `brew install fluidsynth ffmpeg`.
- **Tests: `venv/bin/python -m pytest`** — run before AND after any change.
  The `tests/test_integration.py` smoke tests guard every render mode; the token
  tests pin the DSL. Treat them as the safety net for refactors.
- **Frontend changes: run the browser tests** (`webapp/e2e/`, Playwright; see
  `webapp/README.md` → Browser tests). The frontend has no unit tests.
- Generate (MIDI only): `venv/bin/python music_generator.py --keys '...' --out NAME --no-play`
- Web instrument: `./start-webapp` (builds the UI, serves UI + API on :8753); `./stop-webapp`.
- Render audio: `./play_music --save-wav --sf2 SoundFonts/arachno.sf2 ... ` (thin
  shim over `render.py`).
- Output lands in `output/{midi,audio,metadata}/<slug>/`. `output/`, `metadata/`,
  `SoundFonts/`, and `songs/*.pdf` are gitignored.

## Conventions
- Commit/push only when asked; one logical change per commit; keep tests green.
- Never edit a parser without running the token tests (`tests/test_chord_tokens.py`,
  `tests/test_percussion_tokens.py`, `tests/test_melody.py`), and update
  `docs/reference/token-grammar.md` if the grammar changes.
- Big binaries (SoundFonts) and generated output are never committed.
