# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **Everything sounds the same everywhere** (`.claude/rules/one-sound.md`). Plan approved. Today
   there are five ways of making sound, and no two match. In order, one PR each:
   - **The instrument.** Its player ignores volume, pan and reverb, and its samples die after
     3 seconds: in Leaving Home's far point the drums are 3 dB over the strings instead of 7 dB
     under. Replace it with FluidSynth in the browser, and MuseScore General (MIT) as the
     default. "Open a SoundFont…" takes a file from your computer, remembered in the browser
     and never uploaded; run locally, the picker lists `SoundFonts/`.
   - **Renders and sketches:** `./play_music`, `hear-change` (its own loudness) and the
     built-in synth behind `POST /api/audio`. Then the test that compares them.
   - **ChordBuilder** (`smplr`) and **the home page** (`html-midi-player`).
2. **The rest of how it explains itself.** The home page now tells the story. Still to do:
   - A page listing everything it does, one click from the home page (38 features; plan first).
   - "Explanation" in the docs doesn't list the page on home and stasis, and the docs' front
     page opens with "a token DSL".
   - The app's Docs tab lists every page, old plans and an empty template included.
   - The instrument never mentions home: Reset loads it and doesn't say so, and "+ New" has
     drums. Feels, generated hooks, fills between sections and the mix can't be set in it.
   - The docs still look like a different product.
3. **The docs teach flags that don't exist:** `--melody`, `--melody-key`, `-mode`, `-relative`
   and `-transform`, in the token grammar, the data flow and `docs/token-grammar/`.
4. **A huge length takes all the memory.** `--seconds inf` never ends and had used
   2.6 GB in under a minute; `1e9` fills 1.5 GB in ten seconds. `C::maj7*1000000000`, or `repeat: 1000000000` in a song, does
   the same, in the web app's engine too. Its 600-second limit doesn't catch them.
5. **`play_music` fails with a traceback:** a SoundFont that's missing or isn't one, a
   `--boost-db` that isn't a number, and `--out` with a folder in it (the generator too).
   From another folder it can't find the default SoundFont, and puts the WAV there but the
   MIDI in the project. Without FluidSynth it won't even write the MIDI, and blames a
   `--sf2` nobody typed. On a fresh copy: "the song's soundfont X isn't here, using X".
6. **`play_music` ignores settings and doesn't say so.** `--normalize` and the boosts do
   nothing without `--save-wav`. In `config.json`, default wrapper flags other than
   `--output-dir` do nothing, and default generator flags beat the ones you type.
7. **Takes made in the same second replace each other.** Four quick runs with one `--out`
   keep one take, with a warning.
8. **Flags that don't apply say nothing.** With `--song`: keys, seconds, random roots, full
   progression, chords, chord order and chord interrupters. Also a bass step, bass lock or
   counterpoint setting without the style it needs, a fill rate without fills, and a bass
   or voice style with dense voicing, and a song section's `instrument` under `voices`. The web app greys out the ones for songs.
9. **Small, command line:** no "did you mean" for `--fx`, `--keys-preset` or the flags with
   fixed choices; `music_generator.py` accepts `--no-play` and `--sf2`, which do nothing
   there; `play_music --help` leaves out the generator's flags and doesn't explain half its
   own; the audio guide names files without the date and time they get.
10. **Small, web app:** the strip of bars above the piano roll has a fixed width, so on a wide
   screen it ends halfway and the music looks shorter than it is. Under the roll, a song's
   lead is called "ch4" (open Leaving Home).

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- **Bass styles do nothing on chords no longer than the bass step**, the home's straight eighths included: every
  chord restarts the line, so octaves, walking and the rest only ever play its first note.
  Should a line carry on while the chord stays the same? It changes how music sounds.
- **Audio is very quiet without `--normalize`:** -28 to -37 LUFS, where it aims for -14.
  Should it be on by default?
- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
