# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **Audit how Capricorn explains itself, and how the home page looks** (the user asked for
   this next). List every feature first, interrupters and the thinking behind them included;
   then compare the list with what the site, the apps and the docs say. The home page is too
   busy. It should welcome people who just want to have fun, and make it easy for the
   curious and the technical to go down the rabbit hole: all the depth, one step further in.
   Findings and options before any rewriting.
2. **A huge length takes all the memory.** `--seconds inf` never ends and had used
   2.6 GB in under a minute; `1e9` fills 1.5 GB in ten seconds. `C::maj7*1000000000`, or `repeat: 1000000000` in a song, does
   the same, in the web app's engine too. Its 600-second limit doesn't catch them.
3. **`play_music` fails with a traceback:** a SoundFont that's missing or isn't one, a
   `--boost-db` that isn't a number, and `--out` with a folder in it (the generator too).
   From another folder it can't find the default SoundFont, and puts the WAV there but the
   MIDI in the project. Without FluidSynth it won't even write the MIDI, and blames a
   `--sf2` nobody typed. On a fresh copy: "the song's soundfont X isn't here, using X".
4. **`play_music` ignores settings and doesn't say so.** `--normalize` and the boosts do
   nothing without `--save-wav`. In `config.json`, default wrapper flags other than
   `--output-dir` do nothing, and default generator flags beat the ones you type.
5. **Takes made in the same second replace each other.** Four quick runs with one `--out`
   keep one take, with a warning.
6. **Flags that don't apply say nothing.** With `--song`: keys, seconds, random roots, full
   progression, chords, chord order and chord interrupters. Also a bass step, bass lock or
   counterpoint setting without the style it needs, a fill rate without fills, and a bass
   or voice style with dense voicing. The web app greys out the ones for songs.
7. **Small, command line:** no "did you mean" for `--fx`, `--keys-preset` or the flags with
   fixed choices; `music_generator.py` accepts `--no-play` and `--sf2`, which do nothing
   there; `play_music --help` leaves out the generator's flags and doesn't explain half its
   own; the audio guide names files without the date and time they get.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- **Bass styles do nothing on chords no longer than the bass step**, the home's straight eighths included: every
  chord restarts the line, so octaves, walking and the rest only ever play its first note.
  Should a line carry on while the chord stays the same? It changes how music sounds.
- **The home page's demos are older than the engine.** All 14 come out different now, some
  a little, some a lot (the Bach is 102 seconds instead of 150). Needs a before and after.
- **Audio is very quiet without `--normalize`:** -28 to -37 LUFS, where it aims for -14.
  Should it be on by default?
- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
