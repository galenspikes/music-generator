# How to render audio

*Goal: turn a generation into a normalized WAV. The generator writes MIDI;
`render.py` (or the `./play_music` shim) adds the FluidSynth → ffmpeg audio stage.*

## Prerequisites

```bash
brew install fluidsynth ffmpeg     # audio toolchain
```

FluidSynth has to be 2.6.2 or newer. The SoundFont, MuseScore General (40 MB), downloads
the first time you render.

## It sounds like the web instrument

A render has the same sound as the web instrument: FluidSynth with MuseScore General, at the
settings in
[settings.json](https://github.com/galenspikes/music-generator/blob/main/webapp/shared/sound/settings.json),
which both read. To hear another SoundFont, put the `.sf2` or `.sf3` file in `SoundFonts/`
(git ignores it) and name it: `--sf2 arachno`. `--list-soundfonts` shows what's there.

## Render and keep a WAV

`render.py` consumes its own wrapper flags and forwards the rest to the generator:

```bash
./play_music --save-wav \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

`./play_music` is a thin shim over `render.py`; the two are interchangeable.

## Useful wrapper flags

| Flag | Effect |
|---|---|
| `--save-wav` | render and keep a WAV (otherwise MIDI only) |
| `--sf2 PATH` | SoundFont; without it, the song file's own `soundfont`, then MuseScore General |
| `--fx {none,dry,chorus-super,lush}` | `none` sounds like the web instrument, `dry` has no reverb or chorus |
| `--normalize` | one volume change for the whole piece, to −14 LUFS or as near as its peaks allow |
| `--boost-db N` / `--boost-normalize N` | volume boost (after normalize) |
| `--no-play` | skip playback |
| `--output-dir DIR` | WAV output directory |
| `--stems` | also bounce each voice + drums to its own WAV (needs `--save-wav`) |

## Where output lands

Everything goes under `output/{midi,audio,metadata}/<slug>/`. The `output/` tree is
gitignored.

Next to each `.mid` is a `.args.json` with the settings and the random seed it was
made with. Without `--seed` every take is different; to play one again, run the same
command with the seed from its record (it is also printed when the take is made).

## Tips
- `--normalize` keeps the distance between a piece's quiet and loud parts, and
  leaves its loudest peak at −1 dBTP at most. A `--boost-normalize` of more than
  1 dB on top can therefore clip.

## Stems for external mixing

The engine splits stems by default (`--split-stems`), putting each voice on
its own MIDI channel. Add `--stems` to also bounce each one to its own WAV,
directly importable into a DAW:

```bash
./play_music --save-wav --stems \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

This writes `my_take.wav` (the full mix) plus `my_take_soprano.wav`,
`my_take_alto.wav`, `my_take_tenor.wav`, `my_take_bass.wav`, and
`my_take_drums.wav` alongside it. Stems are raw FluidSynth renders —
`--normalize`/`--boost-db` only apply to the main mix, since independently
loudness-matching each stem would destroy the relative balance between them
(the whole point of exporting stems). Works with `--song` arrangements too.

## See also
[CLI reference](../reference/cli-reference.md) · [architecture — render pipeline](../explanation/architecture.md)
