---
description: One chart followed step by step, from the text you write to the sound you hear, with the code each step lives in.
---

# Data flow in detail

*Explanation — a single trace of how input becomes sound, with the real code
touchpoints. The high-level version is in [architecture.md](architecture.md); this
is the step-by-step, with links to the module each step lives in.*

## The pipeline

```
input ─► expand operators ─► parse ─► realize ─► assemble ─► write MIDI ─► render
(CLI/API/YAML)   *N           tokens   harmony+    event       .mid file    FluidSynth
                              → defs    percussion  timeline                 → ffmpeg
```

Each stage is pure-ish and hands a concrete structure to the next; nothing
downstream reaches back. That's what makes the engine testable in pieces.

## A worked trace

Follow `--keys "C::maj9, A::min11"` with `--perc-main "ebg, er"`:

### 1. Input
Tokens arrive from the CLI (`--keys`, `--perc-main`), a YAML song (`--song`,
[musicgen/arrangement.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/arrangement.py)), or the API
([musicgen/web/generator_api.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/web/generator_api.py), used by the web UI). All three funnel
into the same core.

### 2. Expand operators
`*N` and `[...]*N` are expanded **first**, before any sub-language parses
(`parse_repetition_token` / `parse_chain_repetition`,
[musicgen/chord_tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/chord_tokens.py)). `[C,G]*2` becomes
`C,G,C,G`. After this step the engine only sees flat token lists.

### 3. Parse to structures
Each sub-language has its own parser, all producing plain data:

- **Chords** → `ChordDef` via `parse_colon_key_token`
  ([musicgen/chord_tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/chord_tokens.py)).
  `C::maj9` → `root_pc=0`, `pcs=(0,2,4,7,11)` (C D E G B), `bass_pc=None`.
- **Percussion** → `(beats, [PercHit…])` via `parse_single_token`
  ([musicgen/percussion/tokens.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/tokens.py)).
  `ebg` → `(0.5, [PercHit(note=36), PercHit(note=42)])` — a kick and a closed hat
  together; `er` → `(0.5, [])`, an eighth rest.
- **Melody** (if a song section has a `melody`) → scale-degree notes via `parse_melody`
  ([musicgen/melody.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/melody.py)).

At this point a chord is still just a set of pitch classes — no register, no voicing.

### 4. Realize
- **Harmony:** each `ChordDef` is voiced into SATB by `realize_SATB`
  ([musicgen/voicing.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/voicing.py)), which splits guide vs.
  color tones and calls `pick_soprano`
  (same module) for a voice-led top line.
  `C::maj9` → bass C3, tenor E4, alto D4, soprano B3. See
  [how harmony works](how-harmony-works.md).
- **Percussion:** each cycle, `choose_perc_pattern`
  ([musicgen/percussion/timeline.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/timeline.py)) plays the main pattern or
  substitutes a fill with probability `fill_rate`. Per-hit `prob`/`flam`/`vel` apply
  to the chosen pattern. See [how percussion works](how-percussion-works.md).

### 5. Assemble the timeline
Voices, percussion, and any melody are merged into one ordered list of events
(`place_chords` in [musicgen/composition.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/composition.py), and its percussion
counterpart in [musicgen/percussion/timeline.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/percussion/timeline.py)), sized to `--seconds` (or the section/song length); the
last step is cut short at the end. The events are typed values
([musicgen/events.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/events.py)) — notes, chords, drum hits, tempo/program/control
changes — and silence is one of them: a `Rest` stands for each written rest and
each span a lane doesn't play, so the drum lane covers the piece end to end.

### 6. Write MIDI
`render_events` ([musicgen/events.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/events.py)) applies swing and dispatches the events onto a
`MidiOut` ([musicgen/midiout.py](https://github.com/galenspikes/music-generator/blob/main/musicgen/midiout.py)), which is written to `output/midi/<slug>/…`. Stems are split by default
(`--split-stems`) so each voice/percussion part is separable. This `.mid` is the
engine's actual product — everything after is optional audio.

### 7. Render (optional)
With `--wav`, [sound.py](https://github.com/galenspikes/music-generator/blob/main/sound.py) runs the MIDI through
FluidSynth (→ WAV), and ffmpeg brings it to −14 LUFS unless `--no-normalize`, landing audio
under `output/audio/<slug>/`. See [how to save and export](../how-to/save-and-export.md#on-the-command-line).

## Why this shape

The strict left-to-right flow — *parse to data, realize, assemble, emit* — is what
lets the token tests (`tests/test_chord_tokens.py`, `tests/test_percussion_tokens.py`) pin the parsers in isolation and the
integration tests exercise each mode end to end. There is one way
through it: a song is a list of sections, and a groove is a piece with one.

## See also
[Architecture](architecture.md) · [How harmony works](how-harmony-works.md) ·
[How percussion works](how-percussion-works.md)
