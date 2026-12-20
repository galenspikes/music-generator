# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

**Rebuilds come first** (`docs/design-notes/foundations-survey.md`): the command line, one
way to run the web app, ChordBuilder on the shared foundations, the instrument's June parts
and one look, then the docs. Each needs its own short plan, approved before code. Items
below marked *(rebuild X)* are closed by that rebuild, not fixed on their own.

1. **The browser's FluidSynth is 2.4.6,** with one fault fixed while building (`build_sound.py`).
   When js-synthesizer brings 2.6.2 or newer, drop that fix and raise the version.
2. *(rebuilds D and F)* **The rest of how it explains itself.** The home page now tells the story. Still to do:
   - A page listing everything it does, one click from the home page (38 features; plan first).
   - "Explanation" in the docs doesn't list the page on home and stasis, and the docs' front
     page opens with "a token DSL".
   - The app's Docs tab lists every page, old plans and an empty template included.
   - The instrument never mentions home: Reset loads it and doesn't say so, and "+ New" has
     drums. Feels, generated hooks, fills between sections and the mix can't be set in it.
   - The docs still look like a different product.
3. **A huge length takes all the memory.** `--seconds inf` never ends and had used
   2.6 GB in under a minute; `1e9` fills 1.5 GB in ten seconds. `C::maj7*1000000000`, or `repeat: 1000000000` in a song, does
   the same, in the web app's engine too. Its 600-second limit doesn't catch them.
4. *(rebuild A)* **`play_music` fails with a traceback:** a SoundFont that isn't one, a `--boost-db`
   that isn't a number, and `--out` with a folder in it (the generator too). From another
   folder it puts the WAV there but the MIDI in the project.
5. *(rebuild A)* **`play_music` ignores settings and doesn't say so.** `--normalize` and the boosts do
   nothing without `--save-wav`. In `config.json`, default wrapper flags other than
   `--output-dir` do nothing, and default generator flags beat the ones you type.
6. *(rebuild A)* **Takes made in the same second replace each other.** Four quick runs with one `--out`
   keep one take, with a warning.
7. *(rebuild A)* **Flags that don't apply say nothing.** With `--song`: keys, seconds, random roots, full
   progression, chords, chord order and chord interrupters. Also a bass step, bass lock or
   counterpoint setting without the style it needs, a fill rate without fills, and a bass
   or voice style with dense voicing, and a song section's `instrument` under `voices`. The web app greys out the ones for songs.
8. *(rebuild A)* **Small, command line:** no "did you mean" for `--fx`, `--keys-preset` or the flags with
   fixed choices; `music_generator.py` accepts `--no-play` and `--sf2`, which do nothing
   there; `play_music --help` leaves out the generator's flags and doesn't explain half its
   own; the audio guide names files without the date and time they get.
9. *(rebuild D)* **Small, web app:** the strip of bars above the piano roll has a fixed width, so on a wide
   screen it ends halfway and the music looks shorter than it is. Under the roll, a song's
   lead is called "ch4" (open Leaving Home).
   `webapp/frontend/public/kiss_opening_demo.mid` is an old demo nothing uses, still published.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- **Bass styles do nothing on chords no longer than the bass step**, the home's straight eighths included: every
  chord restarts the line, so octaves, walking and the rest only ever play its first note.
  Should a line carry on while the chord stays the same? It changes how music sounds.
- **Audio is very quiet without `--normalize`:** about -26 LUFS, where it aims for -14.
  Should it be on by default?
- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
