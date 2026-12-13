# Music Generator

A Python music-generation system built around a compact **token DSL** for
chords, percussion, and melody. The engine parses those tokens into harmony,
voice-led SATB parts, and drum hits; assembles them into a MIDI timeline; and
optionally renders audio through FluidSynth. On top of that core sit several
ways to work with it — a scriptable CLI, a browser instrument, a
progression-only PWA, and an arrangement layer for long-form songs.

The token DSL is the core of the project; the
[token grammar reference](docs/reference/token-grammar.md) documents it in
full, and [docs/explanation/architecture.md](docs/explanation/architecture.md)
maps how the modules fit together.

## The project, at a glance

| Piece | What it is | Where |
|---|---|---|
| **Engine** | The token DSL, harmony/voicing, percussion, and MIDI writer. Everything else builds on this. | [`musicgen/`](musicgen/): `chord_tokens.py`, `voicing.py`, `percussion/`, `composition.py`, `midiout.py` |
| **CLI** | Scriptable generation from the command line — every engine parameter as a flag. | `music_generator.py`; see the [CLI reference](docs/reference/cli-reference.md) and [how-to guides](docs/how-to/index.md) |
| **Web instrument** | A browser UI that builds its controls from the engine's own schema — edit chords, voicing, bass, melody, and percussion tokens live and hear the result. | [`webapp/`](webapp/) — see [`webapp/README.md`](webapp/README.md) |
| **ChordBuilder** | A separate, installable (PWA) instrument focused purely on chord progressions: tap-driven, no typing tokens or numbers, with per-chord Strike/Sustain/Arpeggio/Loop playback. | [`webapp/chords-frontend/`](webapp/chords-frontend/), mounted at `/chords`; see the [how-to guide](docs/how-to/use-chordbuilder.md) |
| **Arrangements** | YAML song files that sequence sections into an evolving long-form piece, instead of one looping groove. | `musicgen/arrangement.py`, `songs/*.yml`; see the [how-to guide](docs/how-to/create-an-arrangement.md) |
| **Lead-sheet import** | Turn a chord chart PDF into a working `song.yml`. | `musicgen/leadsheet.py`, `musicgen/leadsheet_extract.py`; see [the how-to guide](docs/how-to/import-a-lead-sheet.md) |

**Live demo:** [the web instrument](https://galenspikes.github.io/music-generator/app/) and [ChordBuilder](https://galenspikes.github.io/music-generator/chordbuilder/) run
entirely in your browser: the Python engine runs in the page via
[Pyodide](https://pyodide.org), with no server. GitHub Pages hosts them next to
the [showcase](https://galenspikes.github.io/music-generator/) (`site/`) and the
[docs](https://galenspikes.github.io/music-generator/docs/). See
[`webapp/README.md`](webapp/README.md#browser-build-no-server). To self-host the
server version instead, use [`Dockerfile`](Dockerfile) or `./start-webapp`.

## Features

### Harmony generation
- Multiple chord families: triads, sevenths, ninths, extended chords, chromatic
  mediants, quartal harmony, suspended chords, lydian dominant.
- SATB voicing styles: block chords, counterpoint lines, arpeggiated patterns,
  and a dense mode that sounds every chord tone.
- Voice leading with suspensions, anticipations, and intelligent part writing.
- Custom chord recipes via colon notation: `root[:inversion][:recipe]`
  (e.g. `C::maj7` for C major seventh, or `C:1:maj7` in first inversion).
- Slash and pedal bass: append `/bass` to a colon token (e.g. `G::maj/C` for G
  major over a C bass), enabling pedals such as `E/A`.

### Percussion system
- Pattern-based drums with fills and interrupters.
- Staged evolution: percussion that develops over time along a fill-rate curve.
- Humanized velocity and timing for a more natural performance.
- A library of pre-configured patterns for common styles.

### Musical styles
- Classical counterpoint with suspensions and anticipations.
- Jazz with extended chords, chromatic mediants, and complex progressions.
- Rock and metal driving rhythms with blast beats and fills.
- Funk pocket grooves with syncopation.
- Latin patterns including salsa and bossa nova clave.
- Ambient arpeggiated textures.

## Getting started

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
# development extras (tests, linting):
venv/bin/pip install -r requirements-dev.txt
```
Audio rendering additionally requires FluidSynth and ffmpeg:
```bash
brew install fluidsynth ffmpeg   # macOS
```

From here, pick a way in:
- **[Tutorial 1: your first groove](docs/tutorials/01-first-groove.md)** —
  the fastest path from a fresh clone to a playing groove.
- **`make demo`** — plays the flagship song (*Kiss On My List*); see
  [Explore the demo library](docs/how-to/explore-the-demo-library.md) for the
  full catalog.
- **The web instrument** — `make webapp`, then see
  [`webapp/README.md`](webapp/README.md) to run the frontend(s) locally.
- **[docs/how-to/](docs/how-to/index.md)** — task-oriented recipes for chord
  progressions, percussion, melodies, arrangements, instruments/voicing,
  and audio rendering.

Output from CLI generation lands in `output/{midi,audio,metadata}/<slug>/`
(gitignored).

## Project structure

```
music-generator/
  music_generator.py      # the CLI: parse argv, render, write output/ + manifest
  render.py               # audio rendering pipeline (FluidSynth, ffmpeg, metadata)
  play_music              # thin shim over render.py
  musicgen/               # the engine: everything the CLI and the web app run on
    errors.py             #   typed exceptions with machine-readable codes
    ground.py             #   the home: what plays when nothing is asked for
    notes.py              #   note names, keys, durations, ChordDef, voice ranges
    instruments.py        #   General MIDI catalog, aliases, resolve_instrument
    recipes.py            #   the chord-recipe catalog (library/chord_recipes.py)
    chord_tokens.py       #   chord token DSL (colon chords, repetition, key expansion)
    percussion/           #   drum_map, tokens (the drum DSL), timeline
    voicing.py            #   SATB / dense / bass / arpeggio / counterpoint voicing
    composition.py        #   progressions, chord families, harmony timelines
    midiout.py            #   MidiOut, the mido-backed MIDI writer
    events.py             #   the event stream and its dispatch onto MidiOut
    params.py             #   the parameter set (CLI flags = API schema) + spec resolution
    arrangement.py        #   renders everything: sections laid end to end; YAML songs
    groove.py             #   a groove (one chart + drum loop) as a one-section piece
    melody.py, lead.py    #   scale-degree melodies and the lead/hook generator
    feel.py               #   genre feel presets (swing, ghost notes, pocket)
    synth.py              #   in-process MIDI -> WAV preview synthesis
    leadsheet.py          #   lead-sheet chord symbols -> tokens, chart IR -> song.yml
    leadsheet_extract.py  #   PDF -> chart IR extraction (text-layer PDFs)
    web/                  #   what the web backend builds on: generator_api (generate /
                          #   validate), param_schema, results, generation_errors,
                          #   token_inspect, storage
  tools/                  # developer scripts (never shipped to the browser)
    chord_reference.py    #   generates the chord-recipe reference (make chords)
    pcset.py              #   pitch-class set analysis (Forte numbers, prime forms) for it
    render_gallery.py     #   batch-renders the demo gallery (make gallery)
    song_cookbook.py      #   the capability-preset recipes the gallery renders
  webapp/                 # web instrument (backend, frontend, ChordBuilder)
  library/                # chord recipes, percussion, key presets, theory demos
  songs/                  # YAML song files
  site/                   # static demo gallery / project showcase (GitHub Pages)
  docs/                   # architecture, grammar, how-to guides, design notes
  tests/                  # pytest suite, one file per module
  output/                 # generated MIDI, audio, and metadata (gitignored)
```

## Library files

- `library/percussion_library.json`: drum-pattern definitions, GM percussion
  mappings, and style-specific patterns.
- `library/chord_recipes.py`: custom chord definitions, extended harmony, and
  inversion support.
- `library/keys_presets.json`: pre-configured key progressions, circle-of-fifths
  sequences, and modal progressions.
- `tools/song_cookbook.py`: pre-configured capability-preset recipes (`make gallery`,
  `docs/how-to/explore-the-demo-library.md`).

## Development

A `Makefile` wraps the common tasks (all using the `./venv` interpreter):

```bash
make install   # create venv + install runtime and dev dependencies
make test      # run the pytest suite
make lint      # ruff check (config in pyproject.toml)
make format    # apply ruff's safe autofixes
make check     # lint + test — run before committing
```

The token DSL is pinned by `tests/test_chord_tokens.py` (chords) and
`tests/test_percussion_tokens.py` (percussion), and `tests/test_integration.py`
exercises every render mode end to end. Run `make check` before and after any change,
and update [docs/reference/token-grammar.md](docs/reference/token-grammar.md) when the grammar changes.
See [docs/how-to/set-up-for-development.md](docs/how-to/set-up-for-development.md) for the full dev walkthrough.

## Documentation

[**docs/index.md**](docs/index.md) is the documentation home, organized by the
[Diátaxis](https://diataxis.fr/) framework (Tutorials · How-to · Reference ·
Explanation).

- [docs/explanation/architecture.md](docs/explanation/architecture.md): module map,
  layering, and data flow — start here.
- [docs/reference/token-grammar.md](docs/reference/token-grammar.md): the chord,
  percussion, and melody mini-languages.
- [docs/how-to/](docs/how-to/index.md): recipes for every generation mode,
  the web instrument, and development setup.
- [docs/explanation/](docs/explanation/): how harmony and percussion work, and the
  design decisions behind the notation.
- [docs/design-notes/](docs/design-notes/): forward-looking plans (refactor,
  roadmap, arrangement, melody, lead-sheet import).

## License

Released under the MIT License. See [LICENSE](LICENSE).
