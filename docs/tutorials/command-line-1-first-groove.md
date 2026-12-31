---
description: A first lesson on the command line. From a fresh copy of the code to a looping groove you can hear, in a few minutes.
---

# On the command line 1 — Your first groove

*A guided lesson: from a fresh clone to a looping groove you can hear, in a few
minutes. Follow every step in order; we favor a guaranteed result over options.*

## 1. Set up

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

For audio (optional but recommended), install the toolchain:

```bash
brew install fluidsynth ffmpeg     # macOS
```

The sounds come from a SoundFont, MuseScore General (40 MB), which downloads the first
time you render.

## 2. Generate your first piece (MIDI only)

```bash
venv/bin/python music_generator.py \
  --keys "C::maj9, A::min11, F::maj7, G::7" \
  --perc-main "qb, eg, qc, eg, qb, eg, qc, eg" \
  --seconds 30 --out first_groove
```

You just made a 30-second looping groove: four lush chords over a kick/hat/snare
beat. The MIDI is under `output/midi/first_groove/`. Open it in any DAW or player.

## 3. Hear it (audio)

```bash
venv/bin/python music_generator.py --wav \
  --keys "C::maj9, A::min11, F::maj7, G::7" \
  --perc-main "qb, eg, qc, eg, qb, eg, qc, eg" \
  --seconds 30 --out first_groove
```

A WAV lands under `output/audio/first_groove/`. Add `--play` to hear it as soon as it's made.

## 4. Make it breathe

Add fills so the loop varies instead of repeating exactly. Append:

```bash
  --perc-interrupters "sc,sc,sd,sd,qc" "eb,eb,qi" \
  --perc-fill-rate 0.25
```

Now ~25% of cycles swap in a fill. Lower `--perc-fill-rate` to 0.05 for a hypnotic
lock; raise it to 0.4 for restlessness. That one knob is the heartbeat of the whole
project — see [how percussion works](../explanation/how-percussion-works.md).

## What you learned

- `--keys` = a looped progression in [colon tokens](../reference/token-grammar.md) —
  honored and cycled by default; see `--random-roots` / `--full-progression`
  for other ways to pick the roots.
- `--perc-main` writes a beat; interrupters + `--perc-fill-rate` add variation.
- A command makes MIDI; `--wav` also writes the audio, and `--play` plays it.

**Next:** [On the command line 2 — Your first song](command-line-2-first-song.md).
