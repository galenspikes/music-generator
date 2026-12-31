---
description: A second lesson on the command line. Turn one looping groove into a piece in sections that develops, written as a song file.
---

# On the command line 2 — Your first song

*A guided lesson: turn a single looping groove into a multi-section piece that
develops. Builds on [Your first groove](command-line-1-first-groove.md).*

## Why sections

A single `--keys` loop is a groove. A *song* is several sections that share
material but **change texture** — that's what makes it evolve instead of repeat.
Songs are written as YAML files and run with `--song`.

## 1. Write it

Create `songs/my_first_song.yml`:

```yaml
title: My First Song
tempo: 100

defaults:
  instrument: epiano
  satb: arpeggio
  chord_length: h
  perc:
    main: "qb, eg, qc, eg, qb, eg, qc, eg"
    interrupters: ["qb, eg, qc, eg, qb, eg, sc, sc, sc, sc, ei"]   # a fill: a snare roll
    fill_rate: 0.08                    # how often the fill takes the groove's place

sections:
  - name: intro
    repeat: 1
    perc: { fill_rate: 0.02 }          # sparse
    keys: "C::maj9, A::min11"

  - name: verse
    repeat: 2
    keys: "C::maj9, A::min11, F::maj7, G::7"

  - name: lift
    repeat: 2
    instrument: saw                    # brighter timbre
    satb: block
    perc: { fill_rate: 0.22 }          # busier
    keys: "F::maj7, G::7, C::maj9, C::maj9"

  - name: outro
    repeat: 1
    perc: { fill_rate: 0.01 }          # settle
    keys: "C::maj9, C::maj9"
```

## 2. Render it

```bash
venv/bin/python music_generator.py --song songs/my_first_song.yml --out my_first_song
# or with audio:
venv/bin/python music_generator.py --wav --song songs/my_first_song.yml --out my_first_song
```

To hear it in the web instrument and change it there, open the file with **⤒ Import**:
it plays the same, and the Song tab shows its sections.

## The lesson

Notice the four sections share chords but differ in **instrument, `satb` style, and
`perc.fill_rate`**, how often the fill under `interrupters` takes the groove's place. A
fill rate needs a fill to play: without one, it does nothing, and the generator says so.
That contrast — sparse intro, fuller verse, bright busy lift,
settling outro — is the arrangement doing the developmental work that a single loop
can't. Keep harmony familiar; vary the texture.

**Next:** shape your own sections with [Create an arrangement](../how-to/create-an-arrangement.md),
and make finished audio with [Save and export](../how-to/save-and-export.md#on-the-command-line).
