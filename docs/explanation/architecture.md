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
   (CLI or API)                                           render.py: FluidSynth
                                                          → WAV → ffmpeg → audio
```

## Module map

The engine is one package, **`musicgen/`**: everything the CLI and the web app
run on, and everything the browser build ships. Inside it sits a **layered
core**, the **render paths** above it, and the **web layer** (`musicgen.web`) on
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
| **`notes`** | Note names and pitch classes, key-name parsing, token durations, `ChordDef`, the four voices' order, ranges and MIDI channels, register helpers. | errors |
| **`instruments`** | General MIDI: the short aliases (`epiano`), the 128-program catalog grouped into families, `resolve_instrument`. | errors, suggest |
| **`recipes`** | The chord-recipe catalog, loaded once from `library/chord_recipes.py`. | paths |
| **`chord_tokens`** | Chord DSL: `parse_colon_key_token`, `*N`/`[...]*N` repetition, `key_roots` expansion. | notes, recipes |
| **`percussion`** | Three layers: **`drum_map`** (letter → GM drum note, the active map), **`tokens`** (the drum DSL, `PercHit`, grid quantisation, pocket specs), **`timeline`** (`PercStage`/`PercPlan`, drum-timeline builders, `build_perc_from_args`). | notes, paths |
| **`voicing`** | `realize_SATB`, `realize_dense`, `build_bass_line`, `build_arpeggio_events`, `build_counterpoint_lines` + voice-leading helpers. | notes |
| **`midiout`** | The `MidiOut` writer — mido-backed Type-1 serializer with stem splitting, humanisation, drum/chord scheduling. | notes, percussion.tokens |
| **`composition`** | `build_progression` + the chord families (`CHORD_FAMILIES`), `build_chord_timeline`, `build_dense_timeline`, `build_harmony_events`. | notes, chord_tokens, voicing |
| **`events`** | The event stream every render path produces: the event types (`Tempo`, `Program`, `Control`, `Note`, `BlockChord`, `DenseChord`, `DrumHits`, and `Rest`, which states each lane's silences), swing, and `render_events`, which dispatches events onto a `MidiOut`. | midiout |
| **`settings`** | The one table of generation settings (`SETTINGS`): each one's kind, default, limits, help text and place on the web rack. The CLI's flags, the web controls and the song format's shared settings are all made from it. `clamp_settings` moves an out-of-range number to the nearest limit and returns a warning. | errors, suggest, ground, notes, composition, voicing |
| **`params`** | The CLI parser made from that table (`build_parser`), and spec resolution shared by every front end: `--vamp`, settings that depend on each other (`apply_arg_normalization`), key presets, song overrides, the CLI's "was this flag set?" predicate. | settings, song_schema, errors, paths |
| **`lanes`** | A `Section` (a stretch of music, resolved) → its events: `build_section`, one builder per lane (chords, drums, harmony and bass, melody, lead), each able to read the lanes before it. Shared by both render paths. | composition, events, percussion, melody, lead |
| **`flat_render`** | `build_flat_midi`: one chord chart + one groove looped to a length, the non-song render path: a single `Section`. | lanes, composition, midiout, percussion, chord_tokens |

Key entry points:

| Concern | Function | Location |
|---|---|---|
| chord token → `ChordDef` | `parse_colon_key_token` | [musicgen/chord_tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/chord_tokens.py) |
| operator expansion (`*N`) | `parse_repetition_token` / `parse_chain_repetition` | [musicgen/chord_tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/chord_tokens.py) |
| percussion token → hits | `parse_single_token` | [musicgen/percussion/tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/tokens.py) |
| interrupter substitution | `choose_perc_pattern` | [musicgen/percussion/timeline.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/timeline.py) |
| a section → its events | `build_section` | [musicgen/lanes.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/lanes.py) |
| SATB voicing | `realize_SATB` | [musicgen/voicing.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/voicing.py) |
| soprano voice-leading | `pick_soprano` | [musicgen/voicing.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/voicing.py) |
| chord event timeline | `build_chord_timeline` | [musicgen/composition.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/composition.py) |
| MIDI serialization | `MidiOut` | [musicgen/midiout.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/midiout.py) |

### Render paths and satellites (in `musicgen/`, each depends on the core)
- **`melody`** → core. The scale-degree melody mini-language and its model,
  used for song-file melody overlays (`melody:` in `songs/*.yml`).
- **`lead`** → notes + melody. The lead/hook generator: states a motif
  (authored in the scale-degree grammar, or generated) and develops it across
  the section's chords onto a dedicated 5th channel (`lead:` in `songs/*.yml`).
- **`feel`** → (leaf, no deps). Genre feel presets: named bundles of the
  groove knobs (swing, ghost notes, pocket, kick-locked bass) that
  `arrangement.build_spec` expands between engine defaults and explicit values
  (`feel:` in `songs/*.yml`).
- **`song_schema`** → core, settings, lead, melody, feel. The song file format: every
  setting and what it accepts; the ones shared with the CLI and the rack come
  from `settings`. `check_song` reports misspelled settings and values, and moves
  out-of-range numbers to their limits with a warning; `arrangement.build_spec`
  runs it first. `to_song`/`from_song` convert between the two spellings.
- **`arrangement`** → core, lanes, song_schema. The arrangement layer: a *song* is global
  settings plus an ordered list of *sections*, each built by `lanes` and
  concatenated into one evolving piece. Driven by YAML song files (`songs/*.yml`).
- **`synth`** → (leaf, mido + numpy). In-process MIDI→WAV synthesis for the
  web preview path (`POST /api/audio`): additive harmonics per GM family plus
  synthesized drums — no FluidSynth binary, no SoundFont. Production-quality
  audio still goes through `render.py` + FluidSynth.
- **`leadsheet`** → notes. Lead-sheet import's deterministic core: `chordsym_to_token`
  maps conventional chord symbols ("Cmaj7", "F#m7b5") to the colon-token DSL; `ir_to_song_yml`
  turns a normalized chart IR into an `arrangement`-ready `song.yml`. See
  [docs/design-notes/leadsheet-import-plan.md](../design-notes/leadsheet-import-plan.md).
- **`leadsheet_extract`** → `leadsheet`. Deterministic text-layer PDF extraction
  (PDF text-layer words via `pdfminer.six` → IR chart): clusters words into lines, classifies chords vs.
  section labels, splits on barlines. Feeds `leadsheet.ir_to_song_yml`; see
  [how-to/import-a-lead-sheet.md](../how-to/import-a-lead-sheet.md).

### The web layer (`musicgen/web/`)
What the web backend builds on, one module per job. Nothing else in
`musicgen` imports it.
- **`generator_api`** → params, flat_render, arrangement and the modules
  below. The **API seam**: `generate(spec)` / `validate(spec)` /
  `generate_song(doc)`, in memory, sharing one render path with the CLI.
- **`param_schema`** → settings, params, arrangement. A JSON spec → the engine's
  namespace, a song's own value for each setting (`song_values`), and
  the UI's parameter list (every setting with a place on the rack).
- **`results`** → notes. The result types and their serializer.
- **`generation_errors`** → errors, percussion. `GenerationError` and
  the classifier that adds a code and a suggestion to every failure.
- **`token_inspect`** → chord_tokens, percussion. `parse_keys` / `parse_perc`:
  tokens described for the editors' chip strips.
- **`storage`** → params, paths, param_schema. Songs, presets and theory demos on disk.

### Front ends (outside the package)
- **`music_generator.py`** → params, flat_render, arrangement. The **CLI**:
  parses `argv`, renders a song or the flat path, writes the `.mid` plus its
  manifest under `output/`, updates the master catalog. Nothing imports it.
- **`render.py`** — the audio wrapper (Python port of the old `play_music` zsh
  script). Pipeline: `music_generator.py → FluidSynth (WAV) → ffmpeg
  (loudnorm/boost) → play`. Consumes wrapper flags (`--sf2`, `--fx`,
  `--normalize`, `--boost-db`, `--save-wav`, …) and forwards the rest to the
  generator.
- **`webapp/backend/`** — the FastAPI app (`app.py`) over `musicgen.web`;
  `inproc.py` drives the same app in-process for the browser build.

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
- **`render_gallery`** — batch-renders the curated demo set (`songs/*.yml` +
  the `tools/song_cookbook.py` presets) to `site/assets/midi/`. Run via `make gallery`.

### Web instrument
- **`webapp/frontend/`** (React + Vite) — the instrument UI. `App.jsx` only
  wires state to the page. The state lives in hooks (`src/hooks/`):
  `usePatch` (the spec and every way to load or reset it), `useLibrary`,
  `useGeneration` (rendering takes into the player), `useSoundBank`,
  `useInstrumentPreview` and the shortcut/welcome hooks. Each tab is its own
  component (`ListenDeck`, `LibraryPage`, `EditorRack` → `Param`,
  `SongEditor`, `Docs`), and the token editors are `HarmonyEditor.jsx`,
  `PercEditor.jsx` and `controls.jsx`. `backend.js` holds the calls to
  `/api`.
- **`webapp/shared/browser-engine/`** — the serverless build: a Web Worker runs
  the engine and `app.py` under Pyodide, and the page's `fetch("/api/...")`
  calls are routed to it, so the React code and every endpoint are the same as
  with the server. `engine.zip` holds `musicgen/`, the backend and the data
  they read — not the CLI or the tools. User data (presets, saved songs)
  persists per device in IndexedDB. GitHub Pages serves this build at `/app/`
  and `/chordbuilder/`.
- **`webapp/chords-frontend/`** (React + Vite) — **ChordBuilder**, a separate,
  installable (PWA) instrument focused purely on chord progressions: a
  tap-driven builder (no typing tokens), per-chord Strike/Sustain/Arpeggio/Loop
  playback, client-side soundfont audition, and a saved-progression library kept on the
  device (browser local storage).
  Its own Vite project, sharing `webapp/shared/` and the same backend, mounted
  at `/chords`. See [how-to/use-chordbuilder.md](../how-to/use-chordbuilder.md).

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
render paths     flat_render         arrangement ──► song_schema, feel
                     │    params          │
                     │       │            │
                     │       ▼            │
                     │    settings        │
                     └────────┬───────────┘
                              ▼
                            lanes ──► lead, melody
                              │
                              ▼
engine        composition ──► chord_tokens, voicing    events ──► midiout
                              │                                    │
                          percussion (drum_map, tokens, timeline)  │
                              ▼                                    ▼
base              notes, instruments, recipes, paths ──────────► errors, suggest

tools/        chord_reference ──► pcset        render_gallery ──► song_cookbook
              (imported by nothing outside tools/)
```

(Arrows point at what a module imports.)

**The invariants**, checked by `tests/test_architecture.py`:
1. **No import cycles**, counting imports inside functions.
2. **The engine is self-contained.** `musicgen` imports nothing of the repo
   outside itself.
3. **Front ends sit on top.** Nothing imports the CLI or `render.py`; only
   the web backend imports `generator_api`.
4. **The web layer sits above the engine.** Only `musicgen.web` and the
   backend import `musicgen.web`.
5. **Tools stay tools.** Nothing outside `tools/` imports them.
6. **An import inside a function needs a stated reason** (e.g. numpy loading
   on the first audio request). Otherwise imports go at the top, where the
   dependency is visible.
7. **The browser bundle is exactly what the backend needs**: every module
   `app.py` and `inproc.py` import (transitively) is in `engine.zip`, and no
   front end or tool is.

Keep it that way — it's what lets each layer be tested and reasoned about in
isolation.

## Data flow, in detail

1. **Input.** Tokens arrive via the CLI (`--keys`, `--perc-main`, …),
   a YAML song file (arrangement mode), or the API (`generator_api`, used by the web UI).
   A song file can itself originate from a lead-sheet PDF:
   `musicgen.leadsheet_extract` → chart IR → `musicgen.leadsheet`'s `ir_to_song_yml` → `song.yml`
   → `musicgen.arrangement`. See [how-to/import-a-lead-sheet.md](../how-to/import-a-lead-sheet.md).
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
7. **Render (optional).** `render.py` runs FluidSynth to WAV, then ffmpeg for
   loudness normalization / boost. Output lands under `output/{midi,audio,metadata}/<slug>/`.

## Root selection (where it plugs in)

The flat (non-arrangement) path always produces a core event timeline; a flag
combination only decides *which chord roots feed it*, in `build_flat_midi`
(`flat_render.py`):

- **default** — `--keys` is honored and cycled to fill the piece (the token
  grammar applies). With no `--keys`, the ground state's home chord is held.
- **`--random-roots`** — shuffles a circle-of-fifths each run, ignoring `--keys`.
- **`--full-progression`** — plays the roots through once with no
  looping/repeats, instead of cycling.
- **`--song`** — a YAML arrangement sequences multiple sections, each a core
  render, instead of the flat path above.

## See also

- [The token system](token-system-report.md) — what the notation is and where it
  came from.
- [Design decisions (ADRs)](decisions/index.md) — *why* the notation is shaped this way.
- [Refactor plan](../design-notes/refactor-plan.md) — the code-health plan; the
  monolith break-up (Tier 3) that produced the layered modules above is complete.
