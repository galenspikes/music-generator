# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

**Rebuilds come first** (`notes/design-notes/foundations-survey.md`): the command line (done), one
way to run the web app (done), ChordBuilder on the shared foundations (done), the instrument's June parts (done)
and one look (plan: `notes/design-notes/one-look-plan.md`, approved; part 1 in review), then the docs. Each needs its own short plan, approved before code. Items
below marked *(rebuild X)* are closed by that rebuild, not fixed on their own.

1. **The browser's FluidSynth is 2.4.6,** with one fault fixed while building (`build_sound.py`).
   When js-synthesizer brings 2.6.2 or newer, drop that fix and raise the version.
2. **The public docs (audit, December 23).** In order of what they cost a visitor; one PR each.
   Nothing here changes how anything sounds.
   1. **The instrument guide says a change re-plays by itself; it doesn't.**
      `docs/how-to/use-the-web-instrument.md` opens with "it regenerates and plays instantly",
      says "Change anything and it re-plays automatically", and under Troubleshooting "fix the
      flagged field and it re-plays"; `webapp/README.md` says "hear it instantly". In a fresh
      browser a change loads the new take and waits for ▶, whether it was playing or stopped,
      which is how the instrument is meant to work. The same page lists "four tabs" (there are
      five: Song is missing) and "Library › My Presets" (the heading is "Presets").
   2. **Tutorial 1 says `--wav` plays the take.** Step 3: "A WAV lands … and plays." Run as
      written, it writes the WAV and plays nothing; `--play` plays.
   3. *(rebuild F)* **The docs don't teach the instrument.** The tutorials and five of the
      seven how-to guides are command-line only and start at `pip install`; the Song tab and
      the drum grid aren't described anywhere a visitor reads (only `architecture.md` names
      the song editor). Someone who presses Docs on the home page lands in a terminal. New
      writing, so a short plan first. With it, a page listing everything it does, one click
      from the home page (38 features).
   4. **"Saved charts" is scratch notes.** `docs/reference/charts.md`, in the Reference
      section: "Curated from old scratch files", "THIS WAS GREAT / MAKE A SHORTER VERSION AND
      WE ARE GOOD", a goal note about releasing an EP, entries titled "billie jean — this is
      the one". Move it to `notes/`.
   5. **The origin story reads as a forensic record.** `explanation/token-system-report.md`
      names a private monorepo ("spatelier"), says the record is "kept privately outside the
      repo", that a layer "carries no AI-assistance fingerprints", cites *Kiss On My List*,
      quotes the EP goal, and ends with an "Honesty rule" addressed to whoever writes next.
      The ADRs carry "Provenance note (honesty)", "review session, paraphrased", "authored
      directly", and ADR-0006 "is what to use externally". "Honest", "honestly" and
      "(be honest)" appear about 25 times across Explanation, several as headings that are
      instructions to the writer. Keep the synthesis claim, the dated decisions and the prior
      art; cut the process. How much of the origin to tell is under "Waiting for the user".
   6. **References to things that are gone.** "(see roadmap)" in ADR-0006 and "and the
      roadmap" in `how-percussion-works.md` (the roadmap is a private note now); ADR-0005's
      "fugue generators" (removed in July); the token-system report's "scale degrees with
      fugal transforms" (no transform can be written in a melody; only the lead generator
      uses them); the README's "a progression-only PWA"; ChordBuilder's history in
      `architecture.md`, `use-the-web-instrument.md` and `webapp/README.md`.
   7. **Notes to ourselves on public pages.** The docs' front page opens "A token DSL for
      chords, percussion, and melody → harmony + voices + percussion → MIDI", and the README's
      first line says "token DSL". The Reference index has "Planned: API reference *(stretch
      goal)*" and "do not hand-edit" instructions (they belong in *Set up for development*);
      About says Contributing is "*(planned)*" and that a record is "kept privately outside the
      repo"; the Explanation index ends "(See the docs plan.)" and leaves out *Stasis and
      function* and the control-surface companion; the empty ADR template is on the docs site
      and in the Docs tab. The chord reference's footer says "**make chords** rebuilds it",
      and the instrument's footer says "in-process seam · 37 parameters".
   8. **Small:** the heading "DRY song structure" in *Create an arrangement* (a programmer's
      acronym), and `webapp/README.md`'s "Browser tests" paragraph, every test in one block.
3. **Feels, generated hooks, fills between sections and the mix can't be set in the
   instrument.** The engine and song files have them. Each is a feature and needs its own plan.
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
- **"Stasis and function" argues with itself,** and it's your essay. It calls the vamp "the
  identity element the engine is missing" and says the app "until recently" couldn't play
  home, while its own table says home is done (December 2026); a heading says "(be honest)";
  one line speaks to you ("When you say the Cmaj7 vamp is what the app *is*"); it ends on a
  model of tonal distance as the next step, which is parked as yours. The control-surface
  companion has the same voice ("against the instrument we want"). Rewrite it yourself, or
  have edits proposed for you to approve?
- **How much of the origin story to tell in public** (audit item 5): the dated design
  sessions of September 2025, the first commit, the songs it was first built to remake.
- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
