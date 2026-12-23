# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

**Rebuilds come first** (`docs/design-notes/foundations-survey.md`): the command line (done), one
way to run the web app (done), ChordBuilder on the shared foundations (done), the instrument's June parts (plan:
`docs/design-notes/instrument-june-parts-plan.md`, approved; parts 1 and 2 done, part 3 in review)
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
3. *(rebuild D)* **Small, web app:** the strip of bars above the piano roll has a fixed width, so on a wide
   screen it ends halfway and the music looks shorter than it is. Under the roll, a song's
   lead is called "ch4" (open Leaving Home).
   `webapp/frontend/public/kiss_opening_demo.mid` is an old demo nothing uses, still published.
4. **A browser test depends on timing:** "Generate & Play works while another take renders,
   and opens on its own take" failed once in a full run (4 at once) on December 21 and
   passed alone and in the next full run. Not reproduced yet.
5. **A browser test can't see a warning:** the song-editor test in `app.spec.mjs` ends with
   `expect(toasts).toHaveCount(0)`, which retries until a warning toast fades (8 s) and then
   passes. Count once instead, as "+ New opens the engine's groove…" now does. Reproduced
   on that test: with a warning on screen, the retrying form passed.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- **Bass styles do nothing on chords no longer than the bass step**, the home's straight eighths included: every
  chord restarts the line, so octaves, walking and the rest only ever play its first note.
  Should a line carry on while the chord stays the same? It changes how music sounds.
- **Audio is very quiet without `--normalize`:** about -26 LUFS, where it aims for -14.
  Should it be on by default?
- **FastAPI in the page,** kept by rebuild B: it adds 2.3 MB to the first download and
  about 1 s of the 3.3 to 3.9 s before the engine is ready (`one-way-to-run-plan.md`).
  Replace it with a table of functions?
- **A bare "Am" in an editor becomes a fixed A minor.** The engine reads `Am` as a bare
  `A` (it drops the `m`, and the chords setting picks the quality), but both editors
  read it as `A::min`, so opening build mode and touching anything writes `A::min` and
  the chord stops following the chords setting. Which should `Am` mean? It changes how
  existing charts sound.
- **The percussion library's grooves use the wrong letters.** Every groove in
  `library/percussion_library.json` is written as if `k` were the kick, `s` the snare and
  `h` the hi-hat (rock: `ekh, eh, esh, eh`), and the accents as if `o` were an open hat,
  `w` a cowbell and `p` a clap. The drum map in the same file plays them as ride cymbal,
  low tom, pedal hi-hat, splash, tambourine and Chinese cymbal. Since #5 (June). Rewrite
  the grooves in the map's letters? It changes how every library groove sounds.
- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
