---
description: Pages to look things up in, complete and exact. The controls, the notation for chords, drums and melody, song files, the command line and error codes.
---

# Reference

*Information-oriented. Dry, complete, accurate. Describes the machinery; does not
explain or teach. Structured for looking things up, not reading start to finish.*

- **[Everything it does](everything-it-does.md)** — every part of the instrument, tab by
  tab and control by control, and what song files and the command line add.
- **[The instrument's controls](instrument-controls.md)** — each control in the
  Editor tab: what it does, what it takes, where it starts and its command-line flag.
  *(Written from the engine's settings by `make controls`.)*
- **[Token grammar](token-grammar.md)** — the normative spec for the chord,
  percussion, and melody mini-languages. *(Source of truth; pinned by
  `tests/test_chord_tokens.py`, `tests/test_percussion_tokens.py` and
  `tests/test_melody.py`.)*
- **[Song format](song-format.md)** — every setting of a `songs/*.yml` file, and what
  it accepts. *(Pinned by `tests/test_song_schema.py`.)*
- **[CLI reference](cli-reference.md)** — every flag of `music_generator.py`.
- **[Chord recipe reference](chord-recipes.md)** — all 81 named recipes with
  their notes, prime form, Forte number, and interval-class vector, with cited
  sources. The interactive
  [explorer](https://galenspikes.github.io/music-generator/chords.html) and the
  instrument's recipe browser show the same catalogue.
- **[Percussion letter map](percussion-letters.md)** — the full drum-letter table.
- **[Error codes](error-codes.md)** — the registry of `ERR_*` codes and
  `error_type` categories the API attaches to failures, and how to add one.
  *(Pinned by `tests/test_errors.py`.)*
