# Capricorn

Capricorn is a free instrument for chords, long hypnotic grooves and whole songs. It runs
in your browser and saves to MIDI.

**[Open the instrument](https://galenspikes.github.io/music-generator/app/)**, with nothing
to install, or start at the [home page](https://galenspikes.github.io/music-generator/)
and press play as you scroll down.

[![Capricorn's drum grid, under "Chords, bass, drums and melody, out as MIDI"](site/assets/previews/app.png)](https://galenspikes.github.io/music-generator/app/)

## How it works

Underneath is a Python engine built around a compact written notation for chords,
percussion and melody. It parses those tokens into harmony, voice-led SATB parts and drum
hits, assembles them into a MIDI timeline, and can render audio through FluidSynth. The
notation is the core of the project: the
[token grammar reference](docs/reference/token-grammar.md) documents it in full.

| Piece | What it is | Where |
|---|---|---|
| **Engine** | The token DSL, harmony/voicing, percussion, and MIDI writer. Everything else builds on this. | [`musicgen/`](musicgen/); its modules are mapped in [architecture.md](docs/explanation/architecture.md) |
| **CLI** | Scriptable generation from the command line — every engine parameter as a flag. | `music_generator.py`; see the [CLI reference](docs/reference/cli-reference.md) and [how-to guides](docs/how-to/index.md) |
| **Web instrument** | A browser UI that builds its controls from the engine's own schema — edit chords (as text or as cards to tap), voicing, bass, melody, and percussion tokens live and hear the result. | [`webapp/`](webapp/) — see [`webapp/README.md`](webapp/README.md) |
| **Arrangements** | YAML song files that sequence sections into an evolving long-form piece, instead of one looping groove. | `musicgen/arrangement.py`, `songs/*.yml`; see the [how-to guide](docs/how-to/create-an-arrangement.md) |

The web instrument runs the same Python engine in the page, via
[Pyodide](https://pyodide.org), with no server. GitHub Pages hosts a nightly build of it next
to the [home page](https://galenspikes.github.io/music-generator/) (`site/`) and the
[docs](https://galenspikes.github.io/music-generator/docs/). See
[`webapp/README.md`](webapp/README.md#the-engine-in-the-page). `./start-webapp` serves
the same build locally, laid out the same way.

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

Everything the instrument does, control by control, is in
[Everything it does](docs/reference/everything-it-does.md).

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
- **[Leave home](docs/tutorials/instrument-1-leave-home.md)** — a tutorial in the web
  instrument, nothing to install: make the home page's music yourself, step by step.
- **[Your first groove, on the command line](docs/tutorials/command-line-1-first-groove.md)** —
  the fastest path from a fresh clone to a playing groove.
- **The web instrument** — `./start-webapp` runs it locally, as the public site
  does; see [`webapp/README.md`](webapp/README.md).
- **[docs/how-to/](docs/how-to/index.md)** — task-oriented recipes for chord
  progressions, percussion, melodies, arrangements, instruments/voicing,
  and audio rendering.

Output from CLI generation lands in `output/{midi,audio,metadata}/<slug>/`
(gitignored).

## Project structure

```
music-generator/
  music_generator.py      # the command line
  sound.py                # what everything plays with: the synth, its settings, the SoundFont
  midiport.py             # a take played live to a MIDI port (--port)
  musicgen/               # the engine, which the command line and the instrument both run
  webapp/                 # the web instrument (see webapp/README.md)
  library/                # chord recipes and drum patterns
  songs/                  # song files
  site/                   # the home page, the chord reference and the live page
  docs/                   # tutorials, how-to guides, reference, explanation
  tools/                  # developer scripts (never shipped to the browser)
  tests/                  # the Python tests (the browser tests are in webapp/e2e/)
```

[docs/explanation/architecture.md](docs/explanation/architecture.md) is the module map:
every module of the engine, the layer it belongs to, and how a take flows through them.

## Library files

- `library/percussion_library.json`: drum-pattern definitions, GM percussion
  mappings, and style-specific patterns.
- `library/chord_recipes.py`: custom chord definitions, extended harmony, and
  inversion support.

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

## The name

Capricorn is a working title, after Capricorn, the house in Mount Kisco, New York, that the
composers Samuel Barber and Gian Carlo Menotti shared. The repository and the site's
address keep the original name, `music-generator`.

## License

Released under the MIT License. See [LICENSE](LICENSE).
