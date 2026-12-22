# Capricorn — web instrument

A schema-driven web UI for [Capricorn](https://github.com/galenspikes/music-generator):
a "digital music box" that exposes every engine parameter as a tactile control
(knobs, switches, chips, token fields) in a modular-synth-style rack. Edit a
chord or percussion token, turn a knob, and hear it instantly.

- **`backend/`** — FastAPI service over `musicgen/web/generator_api.py` (the in-process seam).
  Generation happens in memory; the API returns MIDI plus structured stem info.
- **`frontend/`** — React + Vite. The control surface is generated from the
  engine's own parameter schema, so it always reflects the full feature set.
  `App.jsx` wires the hooks in `src/hooks/` (state) to one component per tab;
  `backend.js` holds the calls to `/api`.
- **`chords-frontend/`** — **ChordBuilder** (part of Capricorn), a
  separate, standalone, installable (PWA) instrument focused purely on chord
  progressions: a tap-driven builder (no typing tokens or numbers —
  root/quality/inversion/bass are all popups and steppers), each chord
  programmable with its own Strike/Sustain/Arpeggio/Loop playback behavior,
  playback through `shared/sound/`, and a searchable, timestamped
  saved-progression library. Shares the same backend but is its own Vite
  project, mounted at `/chords`.
- **`shared/sound/`** — how every page makes sound: FluidSynth, the synth
  `music_generator.py --wav` renders with, in a Web Worker (`synth-worker.js`). `<song-player>` plays a
  MIDI file through it. ChordBuilder writes what it plays as short MIDI takes, and the home page
  imports the player by itself (`player.js`); both load everything from the instrument's
  `sound/` folder, so build `frontend/` too. `settings.json` is how loud it plays and in what room, for
  both. `build_sound.py` adds FluidSynth and the default SoundFont, MuseScore General, to a
  build; it downloads the SoundFont once into `SoundFonts/`, and fixes a fault in FluidSynth's
  browser version that made some instruments too loud.
  A take renders in a few seconds and plays from memory, so **⤓ WAV** is what you hear.
- **`shared/`** — a few fetch wrappers over the API, used by both frontends
  (`frontend/` and `chords-frontend/`) so the token/recipe contract lives in
  one place.

## Run (dev)

`./start-webapp` (from the repo root) builds both apps' browser builds when their
source has changed and serves them as GitHub Pages lays them out, on
http://localhost:8753: `/`, `/app/` and `/chordbuilder/`. It's what the browser tests
drive (`serve.mjs`). To work on the UI against the server instead:

```bash
# backend (from repo root, with the project venv)
PYTHONPATH=$PWD venv/bin/uvicorn app:app --app-dir webapp/backend --port 8753

# main frontend
cd webapp/frontend && npm install && npm run dev

# standalone ChordBuilder instrument
cd webapp/chords-frontend && npm install && npm run dev
```

Each Vite dev server proxies `/api` to the backend; open the printed localhost URL.

## Browser build (no server)

`npm run build:browser` (in either frontend) builds a fully static app into
`dist-browser/`: the engine runs in the page under
[Pyodide](https://pyodide.org) instead of on a server. GitHub Pages hosts it at
`/music-generator/app/` and `/music-generator/chordbuilder/`
(`.github/workflows/pages.yml`).

How it works (`shared/browser-engine/`):

- `build_engine.py` bundles the tracked engine, `backend/app.py` and the data
  it reads into `engine.zip`, with `engine.json` pinning the Pyodide version and
  packages. The pure-Python PyPI dependency, mido, is vendored into the zip,
  so startup never touches PyPI.
- `engine-worker.js` (a Web Worker) loads Pyodide from the jsDelivr CDN, unpacks
  the engine and serves requests through `backend/inproc.py`, which drives the
  real FastAPI app in-process. Every endpoint and error envelope is the server's.
- `install.js` routes the page's same-origin `fetch("/api/...")` calls to the
  worker and shows a loading screen while it starts (about 3–4 s; the first
  visit downloads about 15 MB, cached after that). The console logs how long
  each startup phase took (`[engine] ready …`).
- User data (presets, saved songs) lives in the browser's IndexedDB, per
  device, and every open tab of both apps shares it: the worker loads it before
  each request, and stores it after the ones that save
  (`inproc.saves_user_data`), under a lock the tabs share. ChordBuilder keeps
  its progression library in local storage.
  Export/Import moves settings between devices.
- `smoke.mjs` runs the built bundle under Pyodide in Node; CI runs it on every
  PR (`browser-build` job).

To try it locally, serve a `dist-browser/` folder with any static file server,
for example `python3 -m http.server -d dist-browser`.

## Counting visits

The public site counts visits with [GoatCounter](https://www.goatcounter.com), at
<https://capricorn.goatcounter.com>: the home page, the chord reference, the docs and
both apps. In the apps it also counts that someone played, saved or downloaded a MIDI
(ChordBuilder has no download), once each time the page is opened. `shared/visits.js` is
everything that's sent: the page, the action and the address of the page that linked here.
GoatCounter works out the country and the browser from the request. Any other copy sends
nothing, whatever its address.

To leave your own browser out, open
<https://galenspikes.github.io/music-generator/#dont-count-me> once; `#count-me` undoes it.

## Browser tests

`e2e/` drives both browser builds in Chromium with
[Playwright](https://playwright.dev): the engine boots, a take generates and
plays, every tab renders, a saved song loads (once), a song greys out the
controls that don't apply to it, an out-of-range setting shows a warning, presets and
ChordBuilder progressions survive a reload, and tabs open at the same time keep
each other's presets and songs. An imported settings file plays what's in it, and a
preset or song opens the same whatever was open before. Edits to a song stay in the
Song editor, which opens whatever song is loaded, and new takes are of the edited
song. Saving never takes the place of something else without asking, and neither
app drops unsaved work without asking, the instrument also when its page is closed or
reloaded. An emptied field goes back to its default, and
a delete that fails says so. The drum grid shows the groove that plays, and a click on
it changes one hit. On a phone no tab or section is wider than the screen. The
home page's play buttons play one at a time, load the sounds at the first press, and say so
if they don't load. All three pages download them once between them. On the public address the apps count the page and the action and
nothing else, and on any other address nothing. ChordBuilder plays any group, stops when told
to, and keeps how each chord plays. Any page or console error fails the test. CI
runs it in the `browser-build` job; on failure the report and traces are
uploaded as the `playwright-report` artifact.

```bash
(cd frontend && npm run build:browser)
(cd chords-frontend && npm run build:browser)
cd e2e && npm ci && npx playwright install chromium
npx playwright test          # serves the builds itself (../serve.mjs, port 4173)
```

The frontend has no unit tests, so this suite is what guards UI refactors.

---

Created by **Galen Spikes**. Copyright © 2026 Galen Spikes. Released under the
[MIT License](../LICENSE).
