# Foundations survey (December 2026)

Which parts of the project stand on settled foundations, which still stand on the
early ones, and the plan for bringing every part up to the same level. Each rebuild
below gets a short plan of its own, approved before any code, and then small PRs. A
bug in a part that will be rebuilt is closed by the rebuild, not fixed on its own.

## The level

What the parts rebuilt in December already do, and the rest should:

1. **One definition each.** A setting, a sound, a rule of the grammar, a color: written
   once, and everything else made from it or reading it.
2. **One way to do a thing.** One command, one way to run the web app, one store for
   what you save, one synth.
3. **It sounds and behaves the same everywhere** (`.claude/rules/one-sound.md`), and what
   the tests drive is what people use.
4. **Layers.** Nothing reaches past the layer below it (`tests/test_architecture.py`).
5. **Bad input is said plainly**, and out-of-range numbers move to the limit with a
   warning (`.claude/rules/engine.md`).
6. **Tested where it's used:** the engine by `pytest`, the pages by the browser tests,
   the docs' commands by running them.
7. **Nothing left over:** no file, flag or path that nothing uses.

## Where each part stands

### Settled: build on these

| Part | Why it counts as settled |
|---|---|
| The engine, `musicgen/` | Rebuilt in the refactor (Dec 5–13); layered and checked by a test; 1,320 tests in about 11 seconds. |
| Settings and the song schema | One definition (`musicgen/settings.py`) makes the CLI flags, the web controls and the song-file settings. |
| The sound, `sound.py` and `webapp/shared/sound/` | Rebuilt this week (#106–#109); one synth, one SoundFont, a test that compares browser and render. |
| The home page, `site/index.html` | Rebuilt around the story (Dec 20). |
| Tests, CI, rules and skills | Recent and in use. |

### To rebuild

**A. The command line.** *Done, December 20–21, in #112–#117 (and #118–#119 after).*
`music_generator.py` makes MIDI; `play_music` is a zsh shim over
`render.py`, a port of the June wrapper, which runs the generator as a second program
and reads `Wrote <path>` from what it prints. Two parsers split the flags between them;
`config.json` adds defaults that override what you type; three volume flags do the work
of one; the `--fx` presets change the sound away from the instrument's; it writes a
second record of each take beside the generator's. The rebuild: one command,
`music_generator.py`, that can also write audio (`--wav`, `--normalize`, `--stems`)
through `sound.py` in the same process. Gone: `play_music`, `render.py`, `config.json`,
the FX presets, the boosts, the keys presets. Moves: the hear-change skill's
`listen.py` and the browser test that compares a render with the instrument.
Closes the queue's items on `play_music`, takes that replace each other, flags that
don't apply and the small command-line ones.

**B. One way to run the web app.** *Done, December 21, in #121–#123
([one-way-to-run-plan.md](one-way-to-run-plan.md)).* The public site runs the browser build: the engine in
a Web Worker, saves in the browser. `./start-webapp` runs a different setup: a uvicorn
server, saves on disk, other paths (`/chords/` against `/chordbuilder/`, `/showcase/`
against `/`), so ChordBuilder needs a branch to find its sounds. The browser tests drive
only the browser build, which means what you listen to locally is the one nobody tests.
The rebuild: `./start-webapp` builds and serves the browser build, as the tests do, and the
server mode goes, with its mounts, its `MODE` branches, the `Dockerfile` and the
`/api/soundfonts` folder (the instrument opens a SoundFont from a file). To look at in
the plan: the browser build runs FastAPI, pydantic and Starlette in Pyodide, with the
thread pool patched out, to answer calls that could be a table of functions; how much
that adds to the first load hasn't been measured.

**C. ChordBuilder on the shared foundations.** *Done, December 22, in #125–#128
([chordbuilder-in-the-instrument-plan.md](chordbuilder-in-the-instrument-plan.md)).* Built in July as its own app, and it still
has its own copy of most things:

- the chord grammar, in JavaScript (`tokenFormat.js`, ported from the instrument's
  `HarmonyEditor.jsx`, which has another copy);
- how a chord's notes are placed, in JavaScript (`chordNotes.js`), not the engine's
  voicing, so the same chord can have different notes in ChordBuilder and the instrument;
- its library in `localStorage`, while the instrument's saves are in the engine's store;
- an 809-line stylesheet of its own, and its own way of calling the engine
  (`webapp/shared/api.js` beside the instrument's `backend.js`).

The rebuild: ChordBuilder becomes the instrument's chord editor. Its tap cards replace
`HarmonyEditor.jsx`, the chords you tap are the instrument's, and its grammar, notes,
store and look are the instrument's; `/chordbuilder/` leads there.

**D. The instrument's June parts.** *Done, December 22, in #130–#133
([instrument-june-parts-plan.md](instrument-june-parts-plan.md)). Since this was written,
the instrument opens at home (#100) and C replaced `HarmonyEditor.jsx`'s parser.* The instrument was split into hooks and components on
Dec 5; what's left from June is `HarmonyEditor.jsx` (a JavaScript chord parser),
`PercEditor.jsx`, `controls.jsx` and the stylesheet. `App.jsx` has had 41 commits. The
first load isn't the home: `usePatch.js` starts on a four-chord groove with drums
(`SEED_OVERRIDES`), and the blank song is a second set of defaults written in JavaScript
(`BLANK_SONG`), apart from `musicgen/ground.py`. A refactor, not a rebuild. It keeps opening on
the four-chord groove, defined once. Overlaps the queue's "how it explains itself" (the instrument never mentions home)
and its small web-app items. The rack greys out only what a song decides; a control
waiting on another (a bass step while the bass follows) could grey out too, from the same
`needs` in `musicgen/settings.py` that the warnings come from.

**E. One look.** *Planned: [one-look-plan.md](one-look-plan.md), approved December 22.
Since this was written, ChordBuilder is gone, so nothing reads `theme.css`.*
`webapp/shared/theme.css` has the colors; ChordBuilder imports it, and the home
page copies them. The instrument's stylesheet (1,362 lines) doesn't import it and has 41 colors of
its own; the chord reference has 46; the docs look like another product. The rebuild:
every page reads the one theme. Best done with C and D.

**F. The docs.** Written in July for the product as it was then, and patched since. A, B
and C change what they have to say (the command, how to run the app, ChordBuilder), so
they come after those. The rebuild: tell it as the story (home, leaving, coming back), one
page per thing a person does, and retire the 18 design notes that are finished records.
Takes in the docs half of the queue's "how it explains itself".

### Leftovers to remove

- `library/gm_instruments.txt` and `library/instrument-list.txt`: nothing reads them.
- `PUBLIC_API.md`: promises a stable API and loud notice of breaking changes, which goes
  against "nobody depends on this project yet"; nothing links to it.
- `Dockerfile` and `.dockerignore`: they go with the server mode (B).
- `webapp/frontend/public/kiss_opening_demo.mid` (in the queue).
- `melody.retrograde` and `melody.augment`: nothing in the product reaches them. Kept on
  purpose in December as part of the fugal operations, which are yours to shape.

### Decided (December 20)

- **The FX presets go** (with A), and **so does the server mode, with the Dockerfile** (B).
- **The instrument keeps opening on the four-chord groove** (D): it gets defined once,
  not as `SEED_OVERRIDES` and `BLANK_SONG` in JavaScript beside `musicgen/ground.py`.
- **The keys presets go** (`library/keys_presets.json` and `--keys-preset`, with A).
  **The percussion library stays** (`library/percussion_library.json`).
- **ChordBuilder becomes the instrument's chord editor** (C): its tap cards replace
  `HarmonyEditor.jsx`, and `/chordbuilder/` leads there.

## The plan

| Order | Rebuild | Closes in the queue | Decisions it needs |
|---|---|---|---|
| 1 | A. The command line | `play_music`, same-second takes, flags that don't apply, small CLI | |
| 2 | B. One way to run the web app | | |
| 3 | C. ChordBuilder becomes the instrument's chord editor | | |
| 4 | D and E. The instrument's June parts, one look | how it explains itself (the instrument), small web app | |
| 5 | F. The docs | how it explains itself (the docs) | |

The leftovers go with whichever rebuild touches them, or in one small PR first. The
queue's huge-length item (it takes all the memory) is in the engine, which is settled: it
is fixed as it is. The FluidSynth version waits for js-synthesizer.

The command line comes first because it stands alone and closes the most. The server
mode comes next because it decides how everything after it is run and tested.
