# Rebuild D: the instrument's June parts (plan)

Rebuild D of the [foundations survey](foundations-survey.md). Written December 22, 2026;
the questions were answered the same day (below). **Done** December 22, in #130 (where
things start), #131 (engine knowledge and calls), #132 (controls that do nothing grey
out) and #133 (Home, and the small things).

## What it's for

The instrument was split into hooks and components on December 5, and rebuild C replaced
its chord editor. What's left from June still keeps its own copy of things the engine
already knows, and calls the engine its own ways. The survey called this a refactor, not a
rebuild: nothing here changes how the instrument looks (that's rebuild E) or what it can do.

Measured on `main` after #128:

| What | Where | What's wrong |
|---|---|---|
| Where "+ New" starts | `SEED_OVERRIDES` in `hooks/usePatch.js` | The four-chord groove is written in JavaScript, beside the home in `musicgen/ground.py`. It sets `chords_order: roundrobin`, which does nothing when every chord is spelled out, so every take of a new patch shows a warning: "chords_order does nothing when every chord is spelled out". |
| The blank song | `BLANK_SONG` in `hooks/usePatch.js` | The song the Song editor starts from when no song is loaded: a second set of defaults in JavaScript. Its chart (`C::maj7, A::min7, D::min7, G::7`) isn't the groove's (`C::maj7, A::min9, D::min7, G::13`), and it plays as arpeggios in half notes. |
| How long a step is | `percPattern.js`, `BEATS` | A copy of `DUR_MAP` from `musicgen/notes.py`, with a comment saying so. |
| The drum grid's rows | `PercEditor.jsx`, `SEQ_ROWS` | Drum names written out, where the engine's drum map (`/api/vocab`) already has them. |
| Drum-field suggestions | `PercEditor.jsx`, `COMMON_DRUM_PATTERNS`, `COMMON_CHORD_PATTERNS` | Eight patterns: a second, smaller groove library beside `library/percussion_library.json`. |
| Calls to the engine | `PercEditor.jsx` (`/api/parse-perc`), `Docs.jsx` (`/api/docs`, `/api/recipes`, `/api/docs/<page>`) | Bare `fetch` calls past `webapp/shared/backend.js`, so their errors aren't read the same way. |
| "syntax" links | `HarmonyEditor.jsx`, `PercEditor.jsx` | They open the grammar on GitHub, not on the docs site. |
| Controls that do nothing | the rack | Only what a loaded song decides is greyed out. The engine knows every other case (`needs` in `musicgen/settings.py`) and says it in a warning on each take, which is a toast, again and again. |
| Home | Reset | Reset goes home, then says "Controls reset to defaults." Nothing in the instrument says the word home. |
| The chord cards' controls | `chords/pickers.jsx` | Rebuild C brought its own pills and stepper. `controls.jsx` has `Segmented`, which does what the inversion pills do. |
| Small things (the queue's item 3) | the Listen tab, `public/` | The strip of bars above the piano roll has a fixed width, so on a wide screen it ends halfway. Under the roll, a song's lead is called "ch4". `kiss_opening_demo.mid` is an old demo nothing uses, still published. |

`App.jsx` (210 lines), `controls.jsx` and the hooks are in good shape and stay as they are.

## Requirements

1. **Where things start is defined once, in the engine.** "+ New"'s groove and the blank
   song move into `musicgen/ground.py`, beside the home, and `/api/schema` sends them.
   `usePatch.js` has no musical defaults of its own. "+ New" keeps opening on the
   four-chord groove (decided December 20).
2. **A starting point sets nothing that does nothing.** The groove loses
   `chords_order`, so a new patch's takes have no warning. (Expected to change no note;
   it moves the drum fills, because the setting still drew random numbers. Heard and
   approved December 22.)
3. **The page doesn't copy what the engine knows.** Step lengths and drum names come
   from `/api/vocab`. The drum field's suggestions come from the percussion library.
4. **One client.** Every call goes through `webapp/shared/backend.js`.
5. **A control that does nothing is greyed out, with the reason.** Each take says which
   settings did nothing, and why, from the same `needs` that make the warnings today. The
   rack greys those out and shows the reason on hover. Greyed means it plays no part in
   this take, the way a song's greyed controls do now. You can still change it. Those
   warnings stop being toasts in the instrument; the command line keeps printing them,
   and out-of-range values keep their toast.
6. **The instrument says home.** The Reset button becomes **Home**, and afterwards it says
   "Back home: one Cmaj7, held."
7. **The chord cards use the instrument's controls** where one does the same job:
   `Segmented` for the inversion pills.
8. **The small things:** the bar strip as wide as the roll, the lead called "lead", and
   `kiss_opening_demo.mid` gone.
9. **"syntax" links open the docs site.**
10. **Tested where it's used:** `pytest` for the starting points and the reasons a
    setting does nothing; browser tests for greying out, a new patch's takes having no
    warning, Reset's message and the bar strip's width.

## The PRs

1. **Where things start, in the engine.** The groove and the blank song in
   `musicgen/ground.py`, sent with the schema; `usePatch.js` reads them. The groove loses
   `chords_order`, which moves the drum fills. The blank song takes the groove's chart.
   Both heard and approved December 22. *Done (#130).*
2. **Engine knowledge and calls.** Step lengths, drum names and suggestions from the
   engine; every call through `backend.js`; the "syntax" links. *Done (#131).* The grid's rows
   take the drum map's names ("Bass Drum 1", not "Kick"), the ones the letter legend
   already showed, and the name column widens to fit them. The chord interrupter's three
   rhythms stay in the page: the library has none. Found on the way: the library's
   grooves are written in other letters than its drum map (queued, for you).
3. **Controls that do nothing grey out.** The take says which, and why; the rack shows it. *In review.*
   Each take sends `idle`, every setting that can't change it and why
   (`settings.idle_reasons`), whatever its value, so a control is greyed before it's
   touched. Out-of-range values stay a toast; the command line still warns. *Done (#132).*
4. **Home, and the small things.** The Home button and its message; `Segmented` in the cards; the bar
   strip, "lead" and the old demo. *Done (#133).*

## Out of scope

- **How it looks:** rebuild E. The instrument's stylesheet has 41 colors of its own and
  doesn't read `webapp/shared/theme.css`; it also has five `lamp-*` styles nothing uses.
  E moves every page onto the one theme.
- **Settings the instrument can't reach yet:** feels, generated hooks, fills between
  sections and the mix (the queue's item 2). Each is a feature and needs its own plan.
- **The docs:** rebuild F, including the docs half of the queue's item 2.
- **How anything sounds,** apart from the blank song's chart, which you hear first.

## Questions, answered

Answered December 22, 2026:

1. The blank song takes **"+ New"'s chart**.
2. The drum field's suggestions come **from the percussion library**.
3. The toast for a setting that does nothing **stops** once the control greys out.
4. Reset becomes **Home**.

As first asked:


1. **The blank song.** *(Musical, so you hear it first.)* When you open the Song editor
   with no song loaded, it starts from `C::maj7, A::min7, D::min7, G::7`, twice, arpeggiated,
   in half notes. That's a different chart from "+ New"'s groove. Options: (a) it uses the
   groove's chart, so a new patch and a new song start on the same chords; (b) it starts at
   home, one Cmaj7 held; (c) it stays as it is, only moved into the engine.
   *Recommended: (a),* one starting chart instead of two.
2. **The drum field's suggestions.** Options: (a) they come from the percussion library,
   the same grooves the groove picker offers; (b) they go, since the groove picker beside
   the field already offers the library. *Recommended: (b),* one place to pick a library
   groove.
3. **Warnings about settings that do nothing.** Once those settings grey out, should the
   toast for them stop? The command line keeps printing them. Out-of-range values keep
   their toast either way. *Recommended: stop the toast,* because the greyed control and
   its reason say the same thing without a message on every take.
4. **What Reset says.** Today the button is "Reset", and afterwards it says "Controls reset
   to defaults." Options: (a) keep the button, and say "Back home: one Cmaj7, held."; (b)
   rename the button "Home", and say the same. *Recommended: (b),* since home is what it
   does.
