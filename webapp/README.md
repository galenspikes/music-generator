# Capricorn — web instrument

A schema-driven web UI for [Capricorn](https://github.com/galenspikes/music-generator):
a "digital music box" that exposes every engine parameter as a tactile control
(knobs, switches, chips, token fields) in a modular-synth-style rack. Edit a
chord or percussion token, turn a knob, and press ▶ to hear the new take.

- **`backend/`** — the calls the instrument makes to the engine, plain functions over
  `musicgen/web/generator_api.py` (the in-process seam), listed by method and address.
  It runs in the page, not on a server (see [the engine in the page](#the-engine-in-the-page)).
  Generation happens in memory; the API returns MIDI plus structured stem info.
- **`frontend/`** — React + Vite. The control surface is generated from the
  engine's own parameter schema, so it always reflects the full feature set.
  `App.jsx` wires the hooks in `src/hooks/` (state) to one component per tab. The
  harmony editor's build mode, chord cards to tap, is in `src/chords/`.
  `site/chordbuilder/` sends the old chord builder's address there, and
  `src/chordbuilderProgressions.js` copies progressions saved under it into the Library.
- **`shared/sound/`** — how every page makes sound: FluidSynth, the synth
  `music_generator.py --wav` renders with, in a Web Worker (`synth-worker.js`). `<song-player>` plays a
  MIDI file through it. The home page and the chord reference import the player by itself
  (`player.js`), and load everything from the instrument's `sound/` folder, so build
  `frontend/` too. `settings.json` is how loud it plays and in what room, everywhere. `build_sound.py` adds FluidSynth and the default SoundFont, MuseScore General, to a
  build; it downloads the SoundFont once into `SoundFonts/`, and fixes a fault in FluidSynth's
  browser version that made some instruments too loud.
  A take renders much faster than it plays (half an hour in about a quarter of a minute)
  and plays from memory, kept 16-bit as its WAV holds it (about 10 MB a minute) and made
  into sound a few seconds ahead, so **⤓ WAV** is what you hear. It starts as soon as its beginning
  is made; a line under the seek bar shows how far the rest has got, and playing from past
  it, or **⤓ WAV**, waits for it and says so.
- **`shared/theme.css`** — the one palette and the fonts (a copy of IBM Plex in
  `shared/fonts/`, under the Open Font License, and the symbols Plex hasn't, cut from Noto
  fonts by `tools/symbol_font.py`, so they look the same on every system), for every page: the instrument imports
  it, the home page links it, and `make chords` writes it into the chord reference.
- **`shared/`** — `backend.js`, every call to `/api`, and `chordTokens.js`, a chord
  chart as blocks to edit and back to text.

## Run it

There is one way to run it, the way the public site does. From the repo root,
`./start-webapp` builds the instrument and the docs site if their source has changed (a
few seconds) and serves the site as GitHub Pages lays it out, on http://localhost:8753: the
home page at `/`, the instrument at `/app/`, the docs at `/docs/`. `./stop-webapp` stops
it. After an edit, run `./start-webapp` again and reload the page, or start it with
`./start-webapp --watch`, which stays in the terminal and rebuilds whatever changed each
time a file is saved: then a reload is enough. Ctrl-C stops watching and leaves the server
running. It needs Node and Python 3.

`serve.mjs` is the server, and the browser tests use it too, so they drive what you run.

## The engine in the page

`npm run build` in `frontend/` builds a fully static app into `dist/`: the
engine runs in the page under [Pyodide](https://pyodide.org). GitHub Pages hosts it at
`/music-generator/app/`, rebuilt from `main` once a day (`.github/workflows/pages.yml`).

How it works (`shared/browser-engine/`):

- `build_engine.py` bundles the tracked engine, `backend/app.py` and the data
  it reads into `engine.zip`, with `engine.json` pinning the Pyodide version and
  packages. The pure-Python PyPI dependency, mido, is vendored into the zip,
  so startup never touches PyPI.
- `engine-worker.js` (a Web Worker) loads Pyodide from the jsDelivr CDN, unpacks
  the engine and serves requests through `backend/inproc.py`, which answers each
  call in-process with `app.py`'s own function: the same addresses, answers and
  error envelopes that `tests/test_webapp_api.py` tests.
- `engine.js` starts the worker and answers requests through it. The build puts it
  at `app/engine.js` as well, where the live page (`site/live.html`) imports it to
  ask for takes, as the instrument does.
- `install.js` routes the instrument's same-origin `fetch("/api/...")` calls through
  `engine.js` and shows a loading screen while it starts (a few seconds the first
  time, about 1.5 s after that; the first visit downloads about 7 MB, cached
  after that). The console logs how long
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

`e2e/` drives the site and the instrument's build with [Playwright](https://playwright.dev).
Chromium runs every test. WebKit, Safari's engine, runs the ones tagged `@webkit` (boot, play
and sound) at a Mac's, an iPhone's and an iPad's size. One file for each part:

- **`app.spec.mjs`**, the instrument: the engine boots, a take generates and plays, and
  every tab renders. Saved songs and presets load once, survive a reload, open the same
  whatever was open before, and are shared between open tabs. Saving never replaces
  something without asking, and unsaved work is never dropped without asking. The Song
  editor, the drum grid and the chord cards edit what plays. Warnings show on screen, and
  nothing is wider than a phone.
- **`sound.spec.mjs`**, what it plays: volume, pan and note lengths are heard, a render
  sounds like the instrument, and a SoundFont from your computer plays.
- **`site.spec.mjs`**, the home page and the chord reference: the buttons play one at a
  time, the sounds load at the first press and download once, and the footer names the build.
- **`tutorial.spec.mjs`**, tutorial 1: each of its steps, taken in the instrument as a
  reader takes them (`tutorial-1.mjs`), makes the home page's music for that stop, note
  for note.
- **`visits.spec.mjs`**, counting visits: only on the public address, and only the page
  and the action.

Any page or console error fails a test (`fixtures.mjs`). The test names say the rest. CI
runs the suite in the `browser-build` job; on failure the report and traces are uploaded
as the `playwright-report` artifact.

```bash
(cd frontend && npm run build)
cd e2e && npm ci && npx playwright install chromium webkit
npx playwright test          # serves the build itself (../serve.mjs, port 4173)
```

The frontend has no unit tests, so this suite is what guards UI refactors.

---

Created by **Galen Spikes**. Copyright © 2026 Galen Spikes. Released under the
[MIT License](../LICENSE).
