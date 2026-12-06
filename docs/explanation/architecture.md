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
progression** (from `--keys`, or a shuffled/complete circle-of-fifths) and an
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

The core is a **layered set of engine modules**, surrounded by **satellites**,
with the **front ends** (the CLI, the API seam, the web backend) on top. A
module imports only modules *below* it in the layering: no cycles, and nothing
imports a front end. Import a name from the module that defines it; there are
no re-export shims. `tests/test_architecture.py` enforces these rules.

### Core (layered engine)

| Module | Responsibility | Depends on |
|---|---|---|
| **`errors.py`** | Typed exceptions, all `ValueError`s carrying a machine-readable `error_type`/`code` so the API boundary classifies errors by `isinstance` instead of message regexes: `TokenSyntaxError` and subclasses (a malformed token) and `SpecError` (an invalid spec as a whole). Import-free. | — (base layer) |
| **`mtheory.py`** | Note/pitch-class tables, duration + GM instrument maps, voice ranges + channels, `ChordDef`, key parsing, register helpers, chord-recipe loader. | errors |
| **`theory.py`** | Pitch-class set analysis for the chord recipes: normal/prime form, interval-class vector, Forte number, consonance rating, character flags (symmetry, quartal, whole-tone/octatonic subsets). Feeds `chord_reference.py`'s generated reference; distinct from `mtheory.py` (which is note/instrument plumbing, not set theory). | mtheory |
| **`percussion.py`** | Façade re-exporting the three percussion layers: **`percussion_map.py`** (active drum map load/set/get), **`percussion_tokens.py`** (the token DSL, `PercHit`, grid quantisation, pocket specs), **`percussion_timeline.py`** (`PercStage`/`PercPlan`, drum-timeline builders, `build_perc_from_args`). Import through the façade unless you want one layer. | mtheory |
| **`tokens.py`** | Chord DSL: `parse_colon_key_token`, `*N`/`[...]*N` repetition, `key_roots` expansion. | mtheory |
| **`voicing.py`** | `realize_SATB`, `realize_dense`, `build_bass_line`, `build_arpeggio_events`, `build_counterpoint_lines` + voice-leading helpers. | mtheory |
| **`midiout.py`** | The `MidiOut` writer — mido-backed Type-1 serializer with stem splitting, humanisation, drum/chord scheduling. | mtheory, percussion_tokens |
| **`composition.py`** | `build_progression` + chord-family pickers, `build_chord_timeline`, `build_dense_timeline`, `build_harmony_events`. | mtheory, tokens, voicing |
| **`events.py`** | The event stream every render path produces (`(kind, when, dur, payload)`): swing, and `render_events`, which dispatches events onto a `MidiOut`. | midiout |
| **`params.py`** | The parameter set (`build_parser`, also the web API's schema source) and spec resolution shared by every front end: `--vamp`, guardrails (`apply_arg_normalization`), key presets, song overrides, the CLI's "was this flag set?" predicate. | errors, mtheory, voicing |
| **`flat_render.py`** | `build_flat_midi`: one chord chart + one groove looped to a length, the non-song render path. | composition, events, midiout, percussion, tokens |

Key entry points:

| Concern | Function | Location |
|---|---|---|
| chord token → `ChordDef` | `parse_colon_key_token` | [tokens.py:20](https://github.com/galenspikes/music-generator/blob/main/tokens.py) |
| operator expansion (`*N`) | `parse_repetition_token` / `parse_chain_repetition` | [tokens.py:92](https://github.com/galenspikes/music-generator/blob/main/tokens.py) |
| percussion token → hits | `parse_single_token` | [percussion.py:162](https://github.com/galenspikes/music-generator/blob/main/percussion.py) |
| interrupter substitution | `choose_perc_pattern` | [percussion.py:152](https://github.com/galenspikes/music-generator/blob/main/percussion.py) |
| SATB voicing | `realize_SATB` | [voicing.py:449](https://github.com/galenspikes/music-generator/blob/main/voicing.py) |
| soprano voice-leading | `pick_soprano` | [voicing.py:397](https://github.com/galenspikes/music-generator/blob/main/voicing.py) |
| chord event timeline | `build_chord_timeline` | [composition.py:334](https://github.com/galenspikes/music-generator/blob/main/composition.py) |
| MIDI serialization | `MidiOut` | [midiout.py](https://github.com/galenspikes/music-generator/blob/main/midiout.py) |

### Satellites (each depends on the core)
- **`melody.py`** → core. The scale-degree melody mini-language and its model,
  used for song-file melody overlays (`melody:` in `songs/*.yml`).
- **`lead.py`** → mtheory + melody. The lead/hook generator: states a motif
  (authored in the scale-degree grammar, or generated) and develops it across
  the section's chords onto a dedicated 5th channel (`lead:` in `songs/*.yml`).
- **`feel.py`** → (leaf, no deps). Genre feel presets: named bundles of the
  groove knobs (swing, ghost notes, pocket, kick-locked bass) that
  `arrangement.build_spec` expands between engine defaults and explicit values
  (`feel:` in `songs/*.yml`).
- **`arrangement.py`** → core. The arrangement layer: a *song* is global settings
  plus an ordered list of *sections*, each rendered through the core and
  concatenated into one evolving piece. Driven by YAML song files (`songs/*.yml`).
- **The web layer** — what the web backend builds on, one module per job:
  - **`generator_api.py`** → params, flat_render, arrangement and the modules
    below. The **API seam**: `generate(spec)` / `validate(spec)` /
    `generate_song(doc)`, in memory, sharing one render path with the CLI.
  - **`param_schema.py`** → params. Spec ↔ CLI flags by introspection, and
    the UI's parameter list (`HIDDEN_PARAMS`, `PARAM_ANNOTATIONS`).
  - **`results.py`** → mtheory. The result types and their serializer.
  - **`generation_errors.py`** → errors, percussion. `GenerationError` and
    the classifier that adds a code and a suggestion to every failure.
  - **`token_inspect.py`** → tokens, percussion. `parse_keys` / `parse_perc`:
    tokens described for the editors' chip strips.
  - **`storage.py`** → params. Songs, presets and theory demos on disk.
- **`music_generator.py`** → params, flat_render, arrangement. The **CLI**:
  parses `argv`, renders a song or the flat path, writes the `.mid` plus its
  manifest under `output/`, updates the master catalog. Nothing imports it.
- **`synth.py`** → (leaf, mido + numpy). In-process MIDI→WAV synthesis for the
  web preview path (`POST /api/audio`): additive harmonics per GM family plus
  synthesized drums — no FluidSynth binary, no SoundFont. Production-quality
  audio still goes through `render.py` + FluidSynth.
- **`leadsheet.py`** → mtheory. Lead-sheet import's deterministic core: `chordsym_to_token`
  maps conventional chord symbols ("Cmaj7", "F#m7b5") to the colon-token DSL; `ir_to_song_yml`
  turns a normalized chart IR into an `arrangement.py`-ready `song.yml`. See
  [docs/design-notes/leadsheet-import-plan.md](../design-notes/leadsheet-import-plan.md).
- **`leadsheet_extract.py`** → `leadsheet`. Deterministic text-layer PDF extraction
  (PDF text-layer words via `pdfminer.six` → IR chart): clusters words into lines, classifies chords vs.
  section labels, splits on barlines. Feeds `leadsheet.ir_to_song_yml`; see
  [how-to/import-a-lead-sheet.md](../how-to/import-a-lead-sheet.md).

### Audio + tooling
- **`render.py`** — wrapper (Python port of the old `play_music` zsh script).
  Pipeline: `music_generator.py → FluidSynth (WAV) → ffmpeg (loudnorm/boost) → play`.
  Consumes wrapper flags (`--sf2`, `--fx`, `--normalize`, `--boost-db`,
  `--save-wav`, …) and forwards the rest to the generator.
- **`render_gallery.py`** — batch-renders the curated demo set (`songs/*.yml` +
  `library/song_cookbook.py` presets) to `site/assets/midi/`. Run via `make gallery`.
- **`chord_reference.py`** — generates the chord-recipe reference: reads
  `library/chord_recipes.py`, analyses every recipe with `theory.py`, and writes
  `site/chords.html` (interactive explorer) and
  [docs/reference/chord-recipes.md](../reference/chord-recipes.md) (footnoted table).
  Run via `python chord_reference.py` or `make chords`.

### Web instrument
- **`webapp/backend/`** (FastAPI: `app.py`) — serves the web layer over
  HTTP. `inproc.py` drives the same app in-process (no socket,
  no threads) for the browser build.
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
  with the server. User data (presets, saved songs) persists per device in
  IndexedDB. GitHub Pages serves this build at `/app/` and
  `/chordbuilder/`.
- **`webapp/chords-frontend/`** (React + Vite) — **ChordBuilder**, a separate,
  installable (PWA) instrument focused purely on chord progressions: a
  tap-driven builder (no typing tokens), per-chord Strike/Sustain/Arpeggio/Loop
  playback, client-side soundfont audition, and a saved-progression library kept on the
  device (browser local storage).
  Its own Vite project, sharing `webapp/shared/` and the same backend, mounted
  at `/chords`. See [how-to/use-chordbuilder.md](../how-to/use-chordbuilder.md).

## Dependency layering (the rule)

Inside the core, imports flow strictly upward through the engine layers:

```
front ends    music_generator (CLI)    webapp backend (app, inproc)
                     │                        │
                     │                        ▼
web layer            │         generator_api ──► param_schema, results,
                     │                │          generation_errors
                     │                │     token_inspect, storage
                     └──────────┬─────┘
                                ▼
render paths     flat_render         arrangement ──► lead, melody, feel
                     │    params          │
                     └────────┬───────────┘
                              ▼
engine        composition ──► tokens, voicing      events ──► midiout
                              │                               │
                          percussion (map, tokens, timeline)  │
                              ▼                               ▼
base                       mtheory ──────────────────────► errors
```

(Arrows point at what a module imports.)

**Four invariants**, checked by `tests/test_architecture.py`:
1. **No import cycles**, counting imports inside functions.
2. **Front ends sit on top.** Nothing imports the CLI; only the web backend
   imports `generator_api`. The engine never imports a front end.
3. **The web layer sits above the engine.** Only the web layer and the
   backend import its modules; the engine never does.
4. **An import inside a function needs a stated reason** (e.g. numpy loading
   on the first audio request). Otherwise imports go at the top, where the
   dependency is visible.

Keep it that way — it's what lets each layer be tested and reasoned about in
isolation.

## Data flow, in detail

1. **Input.** Tokens arrive via the CLI (`--keys`, `--perc-main`, …),
   a YAML song file (arrangement mode), or the API (`generator_api`, used by the web UI).
   A song file can itself originate from a lead-sheet PDF:
   `leadsheet_extract.py` → chart IR → `leadsheet.py`'s `ir_to_song_yml` → `song.yml`
   → `arrangement.py`. See [how-to/import-a-lead-sheet.md](../how-to/import-a-lead-sheet.md).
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
  grammar applies). With no `--keys`, falls back to a shuffled circle-of-fifths.
- **`--random-roots`** — shuffles a circle-of-fifths each run, ignoring `--keys`.
- **`--full-progression`** — plays the roots through once with no
  looping/repeats, instead of cycling — either the `--keys` chart or, without
  `--keys`, a full circle-of-fifths walk.
- **`--song`** — a YAML arrangement sequences multiple sections, each a core
  render, instead of the flat path above.

## See also

- [The token system](token-system-report.md) — what the notation is and where it
  came from.
- [Design decisions (ADRs)](decisions/index.md) — *why* the notation is shaped this way.
- [Refactor plan](../design-notes/refactor-plan.md) — the code-health plan; the
  monolith break-up (Tier 3) that produced the layered modules above is complete.
