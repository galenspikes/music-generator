# Capricorn — web instrument

A schema-driven web UI for [Capricorn](https://github.com/galenspikes/music-generator):
a "digital music box" that exposes every engine parameter as a tactile control
(knobs, switches, chips, token fields) in a modular-synth-style rack. Edit a
chord or percussion token, turn a knob, and press ▶ to hear the new take.

- **`backend/`** — the FastAPI app over `musicgen/web/generator_api.py` (the in-process seam).
  It runs in the page, not on a server (see [the engine in the page](#the-engine-in-the-page)).
  Generation happens in memory; the API returns MIDI plus structured stem info.
- **`frontend/`** — React + Vite. The control surface is generated from the
  engine's own parameter schema, so it always reflects the full feature set.
  `App.jsx` wires the hooks in `src/hooks/` (state) to one component per tab. The
  harmony editor's build mode, chord cards to tap, is in `src/chords/`. It was
  ChordBuilder, an app of its own until December 2026: its old address,
  `/chordbuilder/`, is now `site/chordbuilder/`, which leads to it, and the
  instrument copies the progressions people saved there into its Library
  (`src/chordbuilderProgressions.js`).
- **`shared/sound/`** — how every page makes sound: FluidSynth, the synth
  `music_generator.py --wav` renders with, in a Web Worker (`synth-worker.js`). `<song-player>` plays a
  MIDI file through it. The home page and the chord reference import the player by itself
  (`player.js`), and load everything from the instrument's `sound/` folder, so build
  `frontend/` too. `settings.json` is how loud it plays and in what room, everywhere. `build_sound.py` adds FluidSynth and the default SoundFont, MuseScore General, to a
  build; it downloads the SoundFont once into `SoundFonts/`, and fixes a fault in FluidSynth's
  browser version that made some instruments too loud.
  A take renders in a few seconds and plays from memory, so **⤓ WAV** is what you hear.
- **`shared/theme.css`** — the one palette and the fonts (a copy of IBM Plex in
  `shared/fonts/`, under the Open Font License), for every page: the instrument imports
  it, the home page links it, and `make chords` writes it into the chord reference.
- **`shared/`** — `backend.js`, every call to `/api`, and `chordTokens.js`, a chord
  chart as blocks to edit and back to text.

## Run it

There is one way to run it, the way the public site does. From the repo root,
`./start-webapp` builds the instrument if its source has changed (about 2 seconds) and
serves the site as GitHub Pages lays it out, on http://localhost:8753: the home page at
`/`, the instrument at `/app/`. `./stop-webapp` stops
it. After an edit, run `./start-webapp` again and reload the page. It needs Node and
Python 3.

`serve.mjs` is the server, and the browser tests use it too, so they drive what you run.

## The engine in the page

`npm run build` in `frontend/` builds a fully static app into `dist/`: the
engine runs in the page under [Pyodide](https://pyodide.org). GitHub Pages hosts it at
`/music-generator/app/`, rebuilt from `main` each night (`.github/workflows/pages.yml`).

How it works (`shared/browser-engine/`):

- `build_engine.py` bundles the tracked engine, `backend/app.py` and the data
  it reads into `engine.zip`, with `engine.json` pinning the Pyodide version and
  packages. The pure-Python PyPI dependency, mido, is vendored into the zip,
  so startup never touches PyPI.
- `engine-worker.js` (a Web Worker) loads Pyodide from the jsDelivr CDN, unpacks
  the engine and serves requests through `backend/inproc.py`, which drives the
  FastAPI app in-process: the same `app.py`, endpoints and error envelopes that
  `tests/test_webapp_api.py` tests.
- `install.js` routes the page's same-origin `fetch("/api/...")` calls to the
  worker and shows a loading screen while it starts (about 3–4 s; the first
  visit downloads about 15 MB, cached after that). The console logs how long
  each startup phase took (`[engine] ready …`).
- User data (presets, saved songs) lives in the browser's IndexedDB, per
  device, and every open tab shares it: the worker loads it before
  each request, and stores it after the ones that save
  (`inproc.saves_user_data`), under a lock the tabs share.
  Export/Import moves settings between devices.
- `smoke.mjs` runs the built bundle under Pyodide in Node; CI runs it on every
  PR (`browser-build` job).

## Counting visits

The public site counts visits with [GoatCounter](https://www.goatcounter.com), at
<https://capricorn.goatcounter.com>: the home page, the chord reference, the docs and
the instrument. In the instrument it also counts that someone played, saved or downloaded
a MIDI, once each time the page is opened. `shared/visits.js` is
everything that's sent: the page, the action and the address of the page that linked here.
GoatCounter works out the country and the browser from the request. Any other copy sends
nothing, whatever its address.

To leave your own browser out, open
<https://galenspikes.github.io/music-generator/#dont-count-me> once; `#count-me` undoes it.

## Browser tests

`e2e/` drives the site and the instrument's build in Chromium with
[Playwright](https://playwright.dev): the engine boots, a take generates and
plays, every tab renders, a saved song loads (once), a song greys out the
controls that don't apply to it, an out-of-range setting shows a warning, presets
survive a reload, and tabs open at the same time keep
each other's presets and songs. An imported settings file plays what's in it, and a
preset or song opens the same whatever was open before. Edits to a song stay in the
Song editor, which opens whatever song is loaded, and new takes are of the edited
song. Saving never takes the place of something else without asking, and the
instrument doesn't drop unsaved work without asking, also when its page is closed or
reloaded. An emptied field goes back to its default, and
a delete that fails says so. The drum grid shows the groove that plays, and a click on
it changes one hit. On a phone no tab or section is wider than the screen. The
home page's play buttons play one at a time, load the sounds at the first press, and say so
if they don't load. The home page and the instrument download them once between them. On the public address the instrument counts the page and the action and
nothing else, and on any other address nothing. The chord cards build groups, inversions
and repeats, play as the patch voices them, and bring over what was saved in ChordBuilder
once; `/chordbuilder/` leads to them, and an installed ChordBuilder removes itself. Any page or console error fails the test. CI
runs it in the `browser-build` job; on failure the report and traces are
uploaded as the `playwright-report` artifact.

```bash
(cd frontend && npm run build)
cd e2e && npm ci && npx playwright install chromium
npx playwright test          # serves the build itself (../serve.mjs, port 4173)
```

The frontend has no unit tests, so this suite is what guards UI refactors.

---

Created by **Galen Spikes**. Copyright © 2026 Galen Spikes. Released under the
[MIT License](../LICENSE).
