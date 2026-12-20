# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **A home page that's easy to enjoy, with all the depth one step further in.** Audited;
   two playable sketches are made, and the user picks one before any rewriting. What was
   wrong with the old page:
   - About 1,400 words. The first play button is five screens down, after 18 links, and
     nearly seven down on a phone. Every example shows a command to type.
   - 27 of 38 features are missing or only in passing. Interrupters appear once, inside a
     command, and the idea of home nowhere, though it's the best story there is.
   - The site, the apps and the docs look like three different products.
   - "Explanation" in the docs doesn't list the page on home and stasis. The docs' front
     page opens with "a token DSL", and "just want to hear it?" answers `make demo`. The
     app's Docs tab lists every page, old plans and an empty template included.
   - The instrument never mentions home. It opens on a song, "+ New" has drums, and Reset,
     which does load it, doesn't say so. Feels, generated hooks, fills between sections and the mix can't be set in it at all.
   **Then, if the user wants it,** a page listing everything it does, and the docs' order.
2. **The site and docs teach things that aren't so.** `--melody`, `--melody-key`, `-mode`,
   `-relative` and `-transform` aren't flags; `esc` is a snare and a tom, not a snare; the
   Prelude is a piano, not a harpsichord; there's no MP3.
3. **A huge length takes all the memory.** `--seconds inf` never ends and had used
   2.6 GB in under a minute; `1e9` fills 1.5 GB in ten seconds. `C::maj7*1000000000`, or `repeat: 1000000000` in a song, does
   the same, in the web app's engine too. Its 600-second limit doesn't catch them.
4. **`play_music` fails with a traceback:** a SoundFont that's missing or isn't one, a
   `--boost-db` that isn't a number, and `--out` with a folder in it (the generator too).
   From another folder it can't find the default SoundFont, and puts the WAV there but the
   MIDI in the project. Without FluidSynth it won't even write the MIDI, and blames a
   `--sf2` nobody typed. On a fresh copy: "the song's soundfont X isn't here, using X".
5. **`play_music` ignores settings and doesn't say so.** `--normalize` and the boosts do
   nothing without `--save-wav`. In `config.json`, default wrapper flags other than
   `--output-dir` do nothing, and default generator flags beat the ones you type.
6. **Takes made in the same second replace each other.** Four quick runs with one `--out`
   keep one take, with a warning.
7. **Flags that don't apply say nothing.** With `--song`: keys, seconds, random roots, full
   progression, chords, chord order and chord interrupters. Also a bass step, bass lock or
   counterpoint setting without the style it needs, a fill rate without fills, and a bass
   or voice style with dense voicing. The web app greys out the ones for songs.
8. **Small, command line:** no "did you mean" for `--fx`, `--keys-preset` or the flags with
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
