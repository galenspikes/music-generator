# music-generator — agent orientation

Called **Capricorn** wherever people see it (a working title); the repository, the site's
address and the code keep `music-generator`.

A Python MIDI generator: a token DSL for chords/percussion → harmony + voices +
percussion → MIDI, optionally rendered to audio via FluidSynth. Two render
paths: looping ostinato grooves (`--keys …`) and multi-section arrangements (YAML
song files, `--song`). The fugue/process modes and `cook_song.py` were removed in
#30 (July 2026). The main surface is the web instrument (`./start-webapp`, React +
FastAPI in `webapp/`). There is no server: `app.py` runs under Pyodide in a Web Worker
(`webapp/shared/browser-engine/`, `webapp/backend/inproc.py`), on GitHub Pages
(`/app/`, a nightly build of `main` that `pages.yml` publishes only if CI passes) and
under `./start-webapp` alike. Anything the engine imports must stay
pure-Python or ship with Pyodide; the CI `browser-build` job checks this.

## Where things are written down
- **`.claude/rules/`**: how we work, which musical decisions are the user's, that everything
  sounds the same everywhere, and (when
  you touch those files) the engine, web app and public page rules. They load by themselves.
- **`.claude/skills/`**: `fix-to-pr` (a queue item to an open PR), `test-everything`,
  `hear-change` (before/after audio page), `write-music` (sketches to choose from),
  `audit` (find and rank, fix nothing), `redesign-page` (measure, two sketches, build the pick),
  and the theory: `harmony`, `voice-leading`, `post-tonal`.
- **`.claude/queue.md`**: what to work on next.
- **`docs/index.md`** is the map of the docs ([Diátaxis](https://diataxis.fr/) layout):
  - `docs/explanation/architecture.md`: module map, layers, data flow. *Read first to
    know where code lives.*
  - `docs/reference/token-grammar.md`: the chord, percussion and melody mini-languages,
    the project's core asset. Read before touching a parser.
  - `docs/reference/song-format.md`: song files. `songs/leaving-home.yml` is the only demo.
- **`notes/`**: plans, audits and working essays, kept out of the docs site and the
  instrument's Docs tab. Many are finished. `design-notes/refactor-plan.md` is complete;
  `design-notes/roadmap-phase2.md` is ideas, not the queue. New plans go in `notes/design-notes/`.

## Commands
- Set up: `python3 -m venv venv && venv/bin/pip install -r requirements.txt -r requirements-dev.txt`.
  Audio needs `brew install fluidsynth ffmpeg`.
- Python tests: `venv/bin/python -m pytest`. Everything, web apps included:
  `venv/bin/python .claude/skills/test-everything/run.py`.
- Generate MIDI: `venv/bin/python music_generator.py --keys '...' --out NAME`
- Audio: add `--wav` (a WAV beside the take), `--normalize` or `--play`. It sounds like the
  web instrument; `sound.py` has the shared synth, settings and SoundFont.
- Web instrument: `./start-webapp` (builds the browser build and serves it on :8753 as GitHub
  Pages lays it out: `/`, `/app/`); `./stop-webapp`.
- Output lands in `output/{midi,audio}/<slug>/`, which git ignores.
