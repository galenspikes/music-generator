---
description: How to keep what you make, take it to another device, and get it out as audio or as MIDI for a DAW.
---

# How to save and export your music

*Goal: keep what you've made, take it to another device, and get it out as audio or as
MIDI for a DAW. In the instrument first; the [command line](#on-the-command-line), which
writes MIDI and audio files, is at the end.*

## In the instrument

### Save it

- **Save**, in the bar at the top, keeps the controls as a preset. Give it a name and, if you like, a
  description. Tick **Also use as my home preset** and the instrument opens on it from then on.
- On the **Song** tab, **Save song** keeps the song under its title. It's the only Save
  there: the bar's is on the other tabs.

Saving under a name you've already used asks before replacing what's there, and opening
something else asks first if you have changes that aren't saved.

### Find it again

The **Library** tab lists the **Demos**, **My Songs**, any other **Songs** that come with the
instrument, and your **Presets**; the box at the top filters them. Click one to open it. On a preset, **⌂** makes
it the home preset and **×** deletes it, after asking.

What you save stays in this browser, on this device. **⤓ Export** writes the current
settings, with the song if one is open, to a file; **⤒ Import** reads one back, on another
device or in another browser. **⤒ Import** also opens a song file (`.yml`), as the command
line plays it: [Create an arrangement](create-an-arrangement.md#what-only-a-song-file-can-do)
says how.

### Get it out

Under the player on the **Listen** tab:

- **⤓ WAV** is what you hear, as an audio file. A long take starts playing before all of
  it is made: a line under the bar shows how far it has got, and **⤓ WAV** waits for the
  rest (under a minute for an hour and a half) and says so.
- **⤓ MIDI** is the notes and the mix, to finish in a DAW (Logic, Ableton, GarageBand,
  MuseScore). Whatever opens it plays it with its own sounds, so it won't sound quite the
  same.

On the **Song** tab, **⤓ .yml** writes the song that plays as a song file, for the command
line or to keep with your other songs: [Create an arrangement](create-an-arrangement.md#what-only-a-song-file-can-do)
says what goes in it.

## On the command line

The generator writes MIDI; `--wav` also writes the audio, `--play` plays it, and `--port`
sends it to another program as it plays.

### Prerequisites

```bash
brew install fluidsynth ffmpeg     # ffmpeg brings a WAV to −14 LUFS
```

FluidSynth has to be 2.6.2 or newer. The SoundFont, MuseScore General (40 MB), downloads
the first time you render.

### It sounds like the web instrument

A render has the same sound as the web instrument: FluidSynth with MuseScore General, at the
settings in
[settings.json](https://github.com/galenspikes/music-generator/blob/main/webapp/shared/sound/settings.json),
which both read. Only its level differs: the WAV is brought to −14 LUFS, or as near as
its peaks allow, with one volume change for the whole piece, so its quiet and loud parts
keep their distance. Pieces with drums or loud peaks stop short of −14. `--no-normalize`
keeps the instrument's level. To hear another SoundFont, put the `.sf2` or `.sf3` file in `SoundFonts/`
(git ignores it) and name it: `--sf2 arachno`. A name that isn't there is an error that
lists the ones that are.

### Keep a WAV

```bash
venv/bin/python music_generator.py --wav \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

### The flags

| Flag | Effect |
|---|---|
| `--wav` | also write the take as a WAV, at −14 LUFS (below) |
| `--no-normalize` | write the WAV as loud as the web instrument plays it, about −26 LUFS, without ffmpeg |
| `--play` | play the take when it's made |
| `--port NAME` | send the take, as it plays, to a MIDI port (below) |
| `--sf2 NAME` | the SoundFont: a path, or a name in `SoundFonts/`; without it, the song file's own `soundfont`, then MuseScore General |
| `--stems` | also write each part that plays (a voice, the drums, the lead) as its own MIDI file, and with `--wav` its own WAV |

### Where output lands

Each take is named after `--out` and the time it was made, in UTC:
`output/midi/my_take/my_take_2026-12-20_141503.mid`, and with `--wav`
`output/audio/my_take/my_take_2026-12-20_141503.wav`. A take made in the same second
as another gets `_2`, then `_3`: no take replaces another. `--out` is a name, not a
path. The `output/` tree is gitignored.

Next to each `.mid` is a `.args.json` with the settings and the random seed it was
made with, and the audio files, SoundFont and volume change if there are any. Without
`--seed` every take is different; to play one again, run the same command with the
seed from its record (it is also printed when the take is made).

### Stems for external mixing

The engine splits stems by default (`--split-stems`), putting each voice on its own
MIDI channel. Add `--stems` to write each one to its own file too, ready for a DAW:

```bash
venv/bin/python music_generator.py --wav --stems \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

Beside the mix (`my_take_<time>.wav`) this writes `my_take_<time>_soprano.wav`, `_alto`,
`_tenor` and `_bass`; a take with drums also gets `_drums`, and one with a lead `_lead`.
A part that plays nothing gets no file. Every stem gets the mix's volume change, so they
keep the balance they have in it. Works with `--song` arrangements too.

Before it renders, it says how many WAV files it will write and about how big they are:
a WAV is about 10 MB a minute, so a half-hour song with six stems is over 2 GB.

### Play it into another program

`--port` sends a take, as it plays, to a MIDI port, where TouchDesigner, a DAW or a
hardware synth can listen. It needs python-rtmidi, which nothing else does:

```bash
venv/bin/pip install -r requirements-live.txt
```

Make a port for the other program to listen on: on a Mac, open Audio MIDI Setup, show the
MIDI Studio, open the IAC Driver and tick "Device is online"; on Windows, start
[loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) and add a port. Then name
it, or any part of its name:

```bash
venv/bin/python music_generator.py --port iac \
  --keys "C::maj9, A::min11" --seconds 60 --out my_take
```

The take is written as always, then sent in real time at its own tempo, and the command
returns when it ends. Ctrl+C stops it sooner. Either way every note still sounding is let
go, so none hangs. A name that matches no port lists the ports there are.

Each part arrives on its own channel, as in the `.mid`: the voices on 1 to 4 (counted
from 1, as most programs do; with `--no-split-stems` all four share 1), the lead on 5, the
drums on 10, and a layer with its own instrument on a channel of its own. In
TouchDesigner, a MIDI In CHOP listening to the port receives them. Like a `.mid`, what's sent holds the notes and the mix but no
sound: whatever receives it plays it with its own. `--port` doesn't sound here as well, so
it can't be used with `--play`.

## See also
[CLI reference](../reference/cli-reference.md) · [Use the web instrument](use-the-web-instrument.md)
