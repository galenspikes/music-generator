---
description: How the code is laid out. The map of its modules, which of them may use which, and how a chart becomes MIDI and sound.
---

# Architecture

*Explanation — the module map, dependency layering, and data flow. Read this first
to know where code lives.*

## The one-paragraph picture

The system is a **pipeline from text to sound**. A small family of **token
notations** (chords, percussion, melody) is parsed into musical structures;
a **harmony/voicing engine** turns chord tokens into voice-led SATB parts; a
**percussion engine** turns drum tokens into hits; these are assembled into a
timeline of **MIDI events** and written to a `.mid` file. An optional **render**
step turns MIDI into normalized audio via FluidSynth + ffmpeg. A **chord
progression** (from `--keys`, else the home chord; or a shuffled circle-of-fifths) and an
**arrangement** (a YAML song of sections) sit on top of the same core.

```
                       ┌──── root selection ────┐
  token DSL            │ --keys (cycled) ·       │
  (chords/perc/melody) │ --random-roots ·        │      arrangement
        │              │ --full-progression      │   (song.yml sections)
        ▼              └────────────┬────────────┘            │
        │                           ▼                          ▼
   parse tokens  ──►  harmony + voicing  ──►  event timeline  ──►  MIDI file
        │            percussion engine          (notes, hits)          │
        ▼                                                              ▼
   (CLI or API)                                           sound.py: FluidSynth
                                                          → WAV (--wav)
```

## Module map

The engine is one package, **`musicgen/`**: everything the CLI and the web app
run on, and everything the browser build ships. Inside it sits a **layered
core**, **rendering** above it, and the **web layer** (`musicgen.web`) on
top. Outside the package are the **front ends** (the CLI, the audio wrapper,
the web backend) and the **developer tools** (`tools/`). A module imports only
modules *below* it: no cycles, nothing imports a front end, and the package
never imports anything outside itself. Import a name from the module that
defines it; there are no re-export shims. `tests/test_architecture.py` enforces
these rules.

### Core (layered engine)

| Module (`musicgen.`…) | Responsibility | Depends on |
|---|---|---|
| **`errors`** | Typed exceptions, all `ValueError`s carrying a machine-readable `error_type`/`code` so the API boundary classifies errors by `isinstance` instead of message regexes: `TokenSyntaxError` and subclasses (a malformed token) and `SpecError` (an invalid spec as a whole). Import-free. | — (base layer) |
| **`suggest`** | Wording for unknown-name errors: the real names, and "Did you mean…?" for a near miss. | — |
| **`paths`** | Where the engine's data lives: `library/`, `songs/`, `presets/`. | — |
| **`ground`** | The ground state `HOME`: what plays when nothing is asked for (one Cmaj7, straight eighths, e-piano, 120 bpm, static voicing, no drums). The one definition the CLI flag defaults, the song format's `BASE_DEFAULTS` and the percussion fallback all read. | — |
| **`ramp`** | Numbers that move: a section's setting written as a path, `"start:end"`, is a `Ramp` from its first beat to its last; `at(value, beat)` reads a setting, moving or not, where it's used. `number` reads a song's number, a fraction of a beat (`"2/3"`) too. | — |
| **`operators`** | The operators every token language shares: `*N`, groups, and groups fitted to a length (`[e1 e2 e3]=q`, a tuplet). `expand(text, language)` plays them out and hands each token to the language's own reader; a `Language` says how its tokens are separated, read, measured and fitted. A fitted group's notes are placed from exact fractions and marked `straight`, so swing leaves them alone. | errors |
| **`notes`** | Note names and pitch classes, key-name parsing, token durations, `ChordDef`, the four voices' order, ranges and MIDI channels, register helpers. | errors |
| **`instruments`** | General MIDI: the short aliases (`epiano`), the 128-program catalog grouped into families, `resolve_instrument`. | errors, suggest |
| **`recipes`** | The chord-recipe catalog, loaded once from `library/chord_recipes.py`. | paths |
| **`chord_tokens`** | Chord DSL: `parse_colon_key_token`; `key_roots`, a chart played out through `operators`. | notes, recipes, operators |
| **`percussion`** | Three layers: **`drum_map`** (letter → GM drum note, the active map), **`tokens`** (the drum DSL, `PercHit`, pocket specs), **`timeline`** (`PercStage`/`PercPlan`, drum-timeline builders, `plan_percussion`). | notes, paths, ramp, operators |
| **`voicing`** | `realize_SATB`, `realize_dense`, `build_bass_line`, `build_arpeggio_events`, `build_counterpoint_lines` + voice-leading helpers. | notes, ramp |
| **`midiout`** | The `MidiOut` writer — mido-backed Type-1 serializer with stem splitting, humanisation, drum/chord scheduling. | notes, percussion.tokens |
| **`composition`** | `build_progression` + the chord families (`CHORD_FAMILIES`), `place_chords` (when each sounds), `voice_chords` and `voice_dense` (its notes), `build_harmony_events`. | notes, chord_tokens, voicing, ramp |
| **`events`** | The event stream a piece is made of: the event types (`Tempo`, `Program`, `Control`, `Note`, `BlockChord`, `DenseChord`, `DrumHits`, and `Rest`, which states each lane's silences), swing, and `render_events`, which dispatches events onto a `MidiOut`. | midiout |
| **`settings`** | The one table of generation settings (`SETTINGS`): each one's kind, default, limits, help text and place on the web rack. The CLI's flags, the web controls and the song format's shared settings are all made from it. `clamp_settings` moves an out-of-range number to the nearest limit and returns a warning; `idle_reasons` says why a setting can't change anything, from what each one `needs`: the web instrument greys those out, and `idle_settings` warns about them on the command line. | errors, suggest, ground, notes, chord_tokens, composition, voicing |
| **`params`** | The CLI parser made from that table (`build_parser`), and spec resolution shared by every front end: `--vamp`, settings that depend on each other (`apply_arg_normalization`), song overrides, the CLI's "was this flag set?" predicate. | settings, song_schema, errors, paths |
| **`lanes`** | A `Section` (a stretch of music, resolved) → its events: `build_section`, one builder per lane (chords, drums, harmony and bass, melody, lead), each able to read the lanes before it. A song's `Layer` → its events, on its own timeline across the sections: `build_layer`. | composition, events, percussion, melody, lead, ramp, process |

Key entry points:

| Concern | Function | Location |
|---|---|---|
| chord token → `ChordDef` | `parse_colon_key_token` | [musicgen/chord_tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/chord_tokens.py) |
| operator expansion (`*N`, groups, `=d`) | `expand` | [musicgen/operators.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/operators.py) |
| percussion token → hits | `parse_single_token` | [musicgen/percussion/tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/tokens.py) |
| interrupter substitution | `choose_perc_pattern` | [musicgen/percussion/timeline.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/timeline.py) |
| a section → its events | `build_section` | [musicgen/lanes.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/lanes.py) |
| SATB voicing | `realize_SATB` | [musicgen/voicing.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/voicing.py) |
| soprano voice-leading | `pick_soprano` | [musicgen/voicing.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/voicing.py) |
| chord event timeline | `place_chords`, `voice_chords` | [musicgen/composition.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/composition.py) |
| MIDI serialization | `MidiOut` | [musicgen/midiout.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/midiout.py) |

### Rendering and satellites (in `musicgen/`, each depends on the core)
- **`melody`** → core. The scale-degree melody mini-language and its model,
  used for song-file melody overlays (`melody:` in `songs/*.yml`).
- **`lead`** → notes + melody + ramp. The lead/hook generator: states a motif
  (authored in the scale-degree grammar, or generated) and develops it across
  the section's chords onto a dedicated 5th channel (`lead:` in `songs/*.yml`).
- **`feel`** → (leaf, no deps). Genre feel presets: named bundles of the
  groove knobs (swing, ghost notes, pocket, kick-locked bass) that
  `arrangement.build_spec` expands between engine defaults and explicit values
  (`feel:` in `songs/*.yml`).
- **`form`** → (leaf, no deps). Form as a rule: a song's `form` written out as the
  sections one take plays, set going by `times`, `choose`, `shuffle` and `walk`,
  drawn from a stream of the form's own so the same seed gives the same form.
- **`process`** → (leaf, no deps). A section's `process`: its melody's notes, its
  chart's chords or its drum pattern's slots changed each pass (`add`, `subtract`,
  `rotate`), and how long each pass lasts. `lanes` plays a melody or drum process;
  `arrangement` writes a chord process out as the chart and gives a section with a
  process and no length one run of it.
- **`song_schema`** → core, settings, lead, melody, feel, form, process, ramp. The song file format: every
  setting and what it accepts; the ones shared with the CLI and the rack come
  from `settings`. `check_song` reports misspelled settings and values, and moves
  out-of-range numbers to their limits with a warning; `arrangement.build_spec`
  runs it first. `to_song`/`from_song` convert between the two spellings.
- **`arrangement`** → core, lanes, song_schema, form, process. The arrangement layer: a *song* is global
  settings plus an ordered list of *sections*, each built by `lanes` and
  concatenated into one evolving piece. Driven by YAML song files (`songs/*.yml`).

### The web layer (`musicgen/web/`)
What the web backend builds on, one module per job. Nothing else in
`musicgen` imports it.
- **`generator_api`** → params, groove, arrangement and the modules
  below. The **API seam**: `generate(spec)`, in memory, sharing one render path
  with the CLI. A song document comes in as the spec's `song_yaml`.
- **`param_schema`** → settings, params, arrangement. A JSON spec → the engine's
  namespace, a song's own value for each setting (`song_values`), and
  the UI's parameter list (every setting with a place on the rack).
- **`results`** → notes. The result types and their serializer.
- **`generation_errors`** → errors, percussion. `GenerationError` and
  the classifier that adds a code and a suggestion to every failure.
- **`token_inspect`** → chord_tokens, percussion, operators. `parse_keys` / `parse_perc`:
  tokens described for the editors' chip strips.
- **`storage`** → arrangement, params, paths, param_schema. Songs and presets on disk, and
  the demos (`library/demos.json`).

### Front ends (outside the package)
- **`music_generator.py`** → params, groove, arrangement, sound, midiport. The **CLI**:
  parses `argv`, renders a song or a groove, writes the `.mid` and a record of
  its settings and seed under `output/midi/`, and with `--wav` the audio under
  `output/audio/`; `--play` plays it, `--port` sends it to a MIDI port. Nothing imports it.
- **`sound.py`** — what everything plays with, and the steps from a take to audio:
  finds FluidSynth, chooses and downloads the SoundFont, renders a WAV, normalizes it
  with ffmpeg, plays. Its settings are the browser's too
  (`webapp/shared/sound/settings.json`). Standard library only, because the web builds
  use it too.
- **`midiport.py`** — a take sent live to a MIDI output port (`--port`): finds the port by
  part of its name, sends each message at its time, and lets every sounding note go when
  it ends or is stopped. Its backend, `python-rtmidi` (`requirements-live.txt`), is needed
  only here, so the engine stays pure Python.
- **`webapp/backend/`** — the web instrument's calls to the engine (`app.py`): plain
  functions over `musicgen.web`, listed by method and address. `inproc.py` answers each
  call in-process for the browser build: it finds the function, checks the request's
  fields and replies in JSON.

### Developer tools (`tools/`, never shipped)
Run each from the repository root as a module (`python -m tools.<name>`).
- **`chord_reference`** — generates the chord-recipe reference: reads
  `library/chord_recipes.py`, analyses every recipe with `tools.pcset`, and writes
  `site/chords.html` (interactive explorer) and
  [docs/reference/chord-recipes.md](../reference/chord-recipes.md) (footnoted table).
  Run via `make chords`.
- **`pcset`** — pitch-class set analysis for the chord recipes: normal/prime
  form, interval-class vector, Forte number, consonance rating, character flags
  (symmetry, quartal, whole-tone/octatonic subsets). Only the reference
  generator uses it.
- **`render_story`** — renders the music on the home page to `site/assets/midi/`.
  Run via `make story`.

### Web instrument
- **`webapp/frontend/`** (React + Vite) — the instrument UI. `App.jsx` only
  wires state to the page. The state lives in hooks (`src/hooks/`):
  `usePatch` (the spec, every way to load or reset it, and the Song editor's
  draft of its song), `useLibrary`,
  `useGeneration` (rendering takes into the player), `useSoundBank`,
  `useInstrumentPreview` and the shortcut hook. Each tab is its own
  component (`ListenDeck` with its `DemoShelf`, `LibraryPage`, `EditorRack` → `Param`,
  `SongEditor`, `Docs`), and the token editors are `HarmonyEditor.jsx`,
  `PercEditor.jsx` and `controls.jsx`. Every call to `/api` goes through
  `webapp/shared/backend.js`, and chord charts are read and written through
  `webapp/shared/chordTokens.js`. What the engine knows (drum names, step
  lengths, the percussion library, the starting points) comes from `/api/vocab`
  and `/api/schema`, not from copies in the page. The Editor's layout is
  `EditorRack.jsx`: which module each setting is in and where it sits there; each
  setting's module and its name on screen come from `musicgen/settings.py`, through
  `/api/schema`. `Param.jsx` draws one control in its cell.
- **`webapp/shared/browser-engine/`** — the engine in the page: a Web Worker runs
  the engine and `app.py` under Pyodide, and the page's `fetch("/api/...")`
  calls are routed to it. The live page (`site/live.html`) starts the same engine from
  the instrument's build (`app/engine.js`) and asks it for takes. There is no server. `engine.zip` holds `musicgen/`, the
  backend and the data they read — not the CLI or the tools. User data (presets,
  saved songs) persists per device in IndexedDB. GitHub Pages serves the build at
  `/app/`, and `./start-webapp` serves it the same way (`webapp/serve.mjs`). The
  harmony editor's build mode is in `webapp/frontend/src/chords/`.
- **`webapp/shared/sound/`** — how every page makes sound: FluidSynth in a Web Worker,
  with MuseScore General or, in the instrument, a SoundFont the user opens. The files are in
  the instrument's build; the home page and the chord reference use them from
  there, so they download once. The same synth and settings as `sound.py`;
  a browser test compares the two by their audio.

## Dependency layering (the rule)

Imports flow strictly downward:

```
front ends    music_generator (CLI)   render      webapp backend (app, inproc)
                     │                                   │
                     │                                   ▼
musicgen.web         │          generator_api ──► param_schema, results,
                     │                │           generation_errors,
                     │                │           token_inspect, storage
                     └──────────┬─────┘
                                ▼
rendering              groove          params
                         │               │
                         ▼               │
                    arrangement ──► song_schema, feel, form, process
                         │               │
                         │               ▼
                         │            settings
                         └────┬──────────┘
                              ▼
                            lanes ──► lead, melody, process
                              │
                              ▼
engine        composition ──► chord_tokens, voicing    events ──► midiout
                              │                                    │
                          percussion (drum_map, tokens, timeline)  │
                              ▼                                    ▼
base              notes, instruments, recipes, paths ──────────► errors, suggest

tools/        chord_reference ──► pcset        render_story
              (imported by nothing outside tools/)
```

(Arrows point at what a module imports.)

**The invariants**, checked by `tests/test_architecture.py`:
1. **No import cycles**, counting imports inside functions.
2. **The engine is self-contained.** `musicgen` imports nothing of the repo
   outside itself.
3. **Front ends sit on top.** Nothing imports the CLI; only
   the web backend imports `generator_api`.
4. **The web layer sits above the engine.** Only `musicgen.web` and the
   backend import `musicgen.web`.
5. **Tools stay tools.** Nothing outside `tools/` imports them.
6. **An import inside a function needs a stated reason**, in
   `tests/test_architecture.py`. Otherwise imports go at the top, where the
   dependency is visible.
7. **The browser bundle is exactly what the backend needs**: every module
   `app.py` and `inproc.py` import (transitively) is in `engine.zip`, and no
   front end or tool is.

Keep it that way — it's what lets each layer be tested and reasoned about in
isolation.

## Building on it

Nothing here is a stable API yet. Nobody depends on the project, so names and
signatures change when the code is better for it, with no deprecation step; the
commit history says what changed. If you build on it anyway:

- **`generate(spec)` in `musicgen.web.generator_api` is the seam the instrument
  uses**: a spec of CLI flag names in, MIDI bytes, track info and warnings out, in
  memory. The rest of `musicgen.web` (above) is what the web backend builds on, and
  the JSON it sends is the `.as_dict()` of the `results` types.
- **The token parsers are the grammar's reference implementations**
  ([Token grammar](../reference/token-grammar.md)): `chord_tokens`,
  `percussion.tokens`, `melody`. A token they can't read raises a
  `TokenSyntaxError` (a `ValueError`) with an `error_type` and a `code`
  ([Error codes](../reference/error-codes.md)).
- **A name that starts with an underscore is internal**, in every module.
- **Import a name from the module that defines it.** `music_generator.py` is the
  command line only and gives nothing to import; `tools/` and `sound.py` are driven
  by their command lines.

## Data flow, in detail

1. **Input.** Tokens arrive via the CLI (`--keys`, `--perc-main`, …),
   a YAML song file (arrangement mode), or the API (`generator_api`, used by the web UI).
2. **Parse.** Chord colon-tokens → chord definitions (root, pitch classes, bass);
   percussion tokens → timed hits with per-hit modifiers; melody → scale degrees.
   The `*N` / `[...]*N` operators expand first. See
   [reference/token-grammar.md](../reference/token-grammar.md).
3. **Realize harmony.** Each chord is voiced into SATB with voice-leading that
   minimizes motion and avoids static repetition. See
   [how-harmony-works.md](how-harmony-works.md).
4. **Realize percussion.** The main pattern plays each cycle unless an
   **interrupter** is substituted (probability `fill_rate`); per-hit `prob`/`flam`/`vel`
   modifiers apply. See [how-percussion-works.md](how-percussion-works.md).
5. **Assemble.** Voices, percussion, and any melody/lead are merged into one event
   timeline sized to `--seconds` (or the section/song length).
6. **Write MIDI.** The timeline is written to `output/midi/<slug>/…`.
7. **Audio (optional).** With `--wav`, `sound.py` runs FluidSynth to a WAV, and ffmpeg
   brings it to −14 LUFS unless `--no-normalize`. Output lands under `output/{midi,audio}/<slug>/`.

## Root selection (where it plugs in)

Everything is rendered by `arrangement.build_midi`, from sections. Without
`--song` there is one section, a groove, written by `groove_spec` (`groove.py`);
these flags decide *which chord roots feed it*:

- **default** — `--keys` is honored and cycled to fill the piece (the token
  grammar applies). With no `--keys`, the ground state's home chord is held.
- **`--random-roots`** — shuffles a circle-of-fifths each run, ignoring `--keys`.
- **`--full-progression`** — plays the roots through once and stops, instead of
  cycling them for `--seconds`.
- **`--song`** — a YAML arrangement of several sections, instead of a groove.

## See also

- [The token system](token-system-report.md) — what the notation is and where it
  came from.
- [Design decisions (ADRs)](decisions/index.md) — *why* the notation is shaped this way.
