# How to render audio

*Goal: hear a take, or keep it as a WAV that sounds like the web instrument. The
generator writes MIDI; `--wav` also writes the audio, and `--play` plays it.*

## Prerequisites

```bash
brew install fluidsynth ffmpeg     # ffmpeg only for --normalize
```

FluidSynth has to be 2.6.2 or newer. The SoundFont, MuseScore General (40 MB), downloads
the first time you render.

## It sounds like the web instrument

A render has the same sound as the web instrument: FluidSynth with MuseScore General, at the
settings in
[settings.json](https://github.com/galenspikes/music-generator/blob/main/webapp/shared/sound/settings.json),
which both read. To hear another SoundFont, put the `.sf2` or `.sf3` file in `SoundFonts/`
(git ignores it) and name it: `--sf2 arachno`. A name that isn't there is an error that
lists the ones that are.

## Keep a WAV

```bash
venv/bin/python music_generator.py --wav \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

## The flags

| Flag | Effect |
|---|---|
| `--wav` | also write the take as a WAV |
| `--normalize` | the WAV at −14 LUFS, or as near as its peaks allow, with one volume change for the whole piece; implies `--wav` |
| `--play` | play the take when it's made |
| `--sf2 NAME` | the SoundFont: a path, or a name in `SoundFonts/`; without it, the song file's own `soundfont`, then MuseScore General |
| `--stems` | also write each voice and the drums as its own MIDI file, and with `--wav` its own WAV |

## Where output lands

Each take is named after `--out` and the time it was made, in UTC:
`output/midi/my_take/my_take_2026-12-20_141503.mid`, and with `--wav`
`output/audio/my_take/my_take_2026-12-20_141503.wav`. A take made in the same second
as another gets `_2`, then `_3`: no take replaces another. `--out` is a name, not a
path. The `output/` tree is gitignored.

Next to each `.mid` is a `.args.json` with the settings and the random seed it was
made with, and the audio files, SoundFont and volume change if there are any. Without
`--seed` every take is different; to play one again, run the same command with the
seed from its record (it is also printed when the take is made).

## Stems for external mixing

The engine splits stems by default (`--split-stems`), putting each voice on its own
MIDI channel. Add `--stems` to write each one to its own file too, ready for a DAW:

```bash
venv/bin/python music_generator.py --wav --stems \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

Beside the mix (`my_take_<time>.wav`) this writes `my_take_<time>_soprano.wav`, `_alto`,
`_tenor`, `_bass` and `_drums`. With `--normalize` every stem gets the mix's volume
change, so they keep the balance they have in it. Works with `--song` arrangements too.

## See also
[CLI reference](../reference/cli-reference.md) · [architecture](../explanation/architecture.md)
