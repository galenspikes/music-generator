# Rebuild B: one way to run the web app (plan)

Rebuild B of the [foundations survey](foundations-survey.md). Written and approved
December 21, 2026. **Done** the same day, in #121 (`./start-webapp` serves the browser
build), #122 (the server mode goes) and #123 (the docs). Kept as the record.

## What it's for

There are two ways to run the instrument and ChordBuilder, and the one you use locally is
the one nobody tests:

| | The public site and the browser tests | `./start-webapp` |
|---|---|---|
| The engine | in the page, under Pyodide, in a Web Worker | a uvicorn server on :8753 |
| What you save | in the browser (IndexedDB) | on disk, `presets/user/` and `songs/user/` |
| Where things are | `/` home page, `/app/`, `/chordbuilder/` | `/` instrument, `/chords/`, `/showcase/` home page |
| SoundFonts | the default, or a file you open | also lists the files in `SoundFonts/` |
| How it's built | `npm run build:browser` | `npm run build`, a second Vite mode |

Because the two differ, the code has branches to cope. Both apps check
`import.meta.env.MODE`. ChordBuilder looks for its sounds in `../app/sound/` or `../sound/`
depending on which setup is running. Both Vite configs choose a base path and an output
folder by mode. `app.py` mounts five static folders that only the server uses.

After this rebuild, `./start-webapp` serves exactly what GitHub Pages serves, laid out the
same way, and the browser tests drive what you use locally. The server goes.

## What it measured

- **Build time:** a browser build takes about 2 seconds for each app (1.7 s for the
  instrument, 2.1 s for ChordBuilder), engine and sounds included.
- **Saves:** nothing is lost. `presets/user/` and `songs/user/` are empty on this machine.
- **The cost of FastAPI in the page:** FastAPI, pydantic, Starlette and what they need add
  2.3 MB to the first download (pydantic's compiled core is 1.3 MB of that). The rest of a
  first load is Pyodide's 9.4 MB wasm, its 2.5 MB standard library, 0.2 MB of YAML and
  packaging, and our 0.35 MB engine, so the FastAPI stack is about 15% of about 15 MB. The
  files are cached after the first visit.
- **The cost of FastAPI at startup** (read in part 1): in headless Chromium the engine is
  ready 3.9 s after the page starts on a first visit, 3.3 s on a second. Python imports
  take 1.5 s of that, and timed one by one under Node's Pyodide: FastAPI, pydantic and
  Starlette 1.0 s, our engine 0.3 s, `app.py` setting up its routes 0.2 s. So FastAPI is
  about a third of the wait before the first take.

## Requirements

1. `./start-webapp` builds both browser builds when their source has changed, serves them
   with the home page as Pages lays them out (`/`, `/app/`, `/chordbuilder/`) and opens
   the instrument. `./stop-webapp` stops it. It stays on port 8753.
2. One server file for the local run and the browser tests: `webapp/e2e/serve.mjs`
   already does this layout, and it moves up to `webapp/serve.mjs`.
3. One build per app: `npm run build` makes the browser build. The second Vite mode, its
   output folder and every `MODE` branch go.
4. What goes with the server: uvicorn, the CORS middleware, the static mounts,
   `/api/soundfonts` and `/soundfonts`, the Vite dev proxies, the Makefile's `webapp`
   target, `Dockerfile` and `.dockerignore`.
5. What stays: `app.py` is still the engine's front door, run in the page by
   `inproc.py`. `tests/test_webapp_api.py` keeps testing it through `TestClient`, which
   is the same app the browser runs.
6. Every place that says how to run the app says the new way: `README.md`, `CLAUDE.md`,
   `webapp/README.md`, `docs/how-to/use-the-web-instrument.md`, the write-music skill and
   the architecture page.
7. Nothing changes in how anything sounds. The engine and the synth are the same code, and
   the browser test that compares a render with the instrument still holds them together.

## The PRs

1. **`./start-webapp` serves the browser build.** Move `serve.mjs`, build with
   `build:browser`, serve and open `/app/`. Add a test that the layout it serves is the
   one `pages.yml` assembles. Read the worker's startup timings for the import cost.
   Nothing is removed yet, so this part can be backed out on its own.
2. **The server mode goes.** Everything in requirement 4, the `MODE` branches, and
   `build:browser` becomes `build` (in `pages.yml`, `ci.yml`, the e2e setup and the
   test-everything skill). The instrument's SoundFont menu stops asking for a folder
   listing.
3. **The docs say the one way.** Everything in requirement 6, and the queue and the
   survey mark B done.

## Out of scope

- **Replacing FastAPI in the page with a table of functions.** It could save the 2.3 MB
  and the thread-pool patch, but it's a change to how every call is made and tested. It
  should be decided on its own, with the import time from part 1 in hand. B keeps
  FastAPI.
- **The docs site at `/docs/` locally.** Pages builds it with MkDocs. The app's Docs tab
  reads the same pages from inside the engine. Serving MkDocs locally belongs with the
  docs rebuild (F).
- **ChordBuilder's own copies** of the grammar, notes and store. That's rebuild C.
- **The leftover `kiss_opening_demo.mid`** stays in the queue's web-app item.

## Open questions

1. **Hot reload goes.** Today, `npm run dev` reloads the page as you edit, against the
   server. After B, an edit means running `./start-webapp` again (about 2 seconds per
   app that changed) and reloading. *Recommended: accept it.* A watch mode can come
   later if it gets in the way.
2. **The SoundFonts in `SoundFonts/`** (Timbres of Heaven and Arachno here) stop showing in
   the instrument's menu. You open each one once from the picker, and the browser keeps
   it from then on, as it does on the public site. The CLI's `--sf2` still finds them in
   the folder. *Recommended: accept it.* The alternative is having the local server list
   that folder, which makes local differ from the public site again.
3. **Saves become per browser.** What you save at `localhost:8753` stays in that browser,
   apart from what you save on the public site, and Export/Import moves it between them.
   *Recommended: accept it.* That's how the public site already works.
