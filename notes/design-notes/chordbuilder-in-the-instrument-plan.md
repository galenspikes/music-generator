# Rebuild C: ChordBuilder becomes the instrument's chord editor (plan)

Rebuild C of the [foundations survey](foundations-survey.md). Written December 21, 2026,
and approved the same day with the answers below. **Done** December 22, in #125 (one
parser, one client), #126 (the tap cards), #127 (saved progressions come along) and #128
(ChordBuilder goes, and `/chordbuilder/` leads to the instrument).

## What it's for

ChordBuilder was built in July as its own app, and it still keeps its own copy of almost
everything the instrument already has. The same chord can sound different in the two
apps, and a fix to one leaves the other behind.

| | ChordBuilder (`webapp/chords-frontend/`) | The instrument (`webapp/frontend/`) |
|---|---|---|
| Reading chord tokens | `tokenFormat.js` | `HarmonyEditor.jsx`, a second copy that differs: it treats a `[..]*N` group as raw text, and allows a bare root (a root with no quality, which takes its chord family from the chords setting); ChordBuilder always gives a quality |
| Which notes a chord plays | `chordNotes.js`: every chord in close position from middle C, bass an octave down | the engine's voicing, `voicing.realize_SATB` |
| How a chord plays | per chord: strike, sustain or arpeggio, and the whole progression once or looped | the rack's rhythm, voicing and instrument settings |
| Instruments | four of its own (grand piano, e-piano, strings, choir) | every General MIDI instrument, from the engine |
| What you save | progressions in `localStorage` (`chords_library_v1`) | presets and songs in the engine's store, in IndexedDB |
| Calling the engine | `webapp/shared/api.js` | `webapp/frontend/src/backend.js`, plus `api.js` for one call |
| Look | an 809-line stylesheet of its own | its own 1,362-line stylesheet |
| Its own app | a Vite project, a PWA, `/chordbuilder/`, 9 browser tests | |

After this rebuild there's one app. Its chord editor is ChordBuilder's tap cards (root,
quality, inversion and bass from popups, ×N steppers, groups, the locked dice), editing
the instrument's own chords. They're read by one parser, played by the engine and saved
in the one store. `/chordbuilder/` leads to it.

The survey settled the direction on December 20: the tap cards replace
`HarmonyEditor.jsx`'s build mode, and `/chordbuilder/` leads to the instrument. This plan
covers the rest.

## Requirements

1. **One chord-token parser in JavaScript,** in `webapp/shared/`, used by every page.
   It reads everything the grammar allows: bare roots, groups, inversions, slash bass,
   ×N. A token it can't place stays as text, unchanged.
2. **The instrument's harmony editor has two modes:** the tap cards, and the token text
   (its "code" mode, kept as it is). They edit the same chords, and what the strip below
   says "plays" comes from the engine.
3. **A tapped card plays the chord the way the instrument will.** What exactly is open
   question 1.
4. **One API client:** `backend.js`, with `parseKeys` moved in and `webapp/shared/api.js`
   gone.
5. **Saved progressions aren't lost.** Anyone who saved progressions in ChordBuilder
   finds them in the instrument's library (open question 3).
6. **`/chordbuilder/` leads to the instrument,** for links and bookmarks anywhere, and an
   installed ChordBuilder app is switched over instead of being left on an old cached copy.
   The old service worker is replaced by one that removes itself.
7. **One look:** the cards use the instrument's stylesheet and `webapp/shared/theme.css`.
   ChordBuilder's stylesheet goes.
8. **What goes:** `webapp/chords-frontend/` entirely (its Vite project, PWA, stylesheet,
   `chordNotes.js`, `progressionStore.js`, its four instruments), `HarmonyEditor.jsx`'s
   build mode, `webapp/shared/api.js`, and ChordBuilder's place in `pages.yml`,
   `serve.mjs`, `./start-webapp`, CI and the test-everything skill.
9. **Its browser tests move with it.** Building a progression, groups at ×1, a chord
   without a quality, stop, and sounds that don't load are tested in the instrument.
   Tests of things that go (per-chord modes, ChordBuilder's own library) go with them.
10. **Pages that link to it say where it is now:** the home page, the chord reference
    (`tools/chord_reference.py`, then `make chords`), the instrument's top bar and footer,
    the sitemap, `docs/how-to/use-chordbuilder.md` (folded into the instrument's how-to),
    the READMEs, `CLAUDE.md` and the architecture page.

## The PRs

0. **Before any code that changes a sound:** a `hear-change` page for open questions 1
   and 2. It plays a few progressions the way ChordBuilder plays them today, then the way
   the instrument would play a tapped chord. You choose.
1. **One parser and one client.** `tokenFormat.js` moves to `webapp/shared/`, learns bare
   roots, and both apps use it. `HarmonyEditor.jsx` drops its copy. `parseKeys` moves into
   `backend.js`. Nothing changes for anyone, and the browser tests of both apps prove it.
2. **The tap cards in the instrument.** ChordCard, GroupCard, the pickers, the stepper and
   the dice move into `webapp/frontend/`, styled from the instrument's stylesheet and the
   theme. They replace the build mode. A tapped chord plays as decided in step 0.
3. **Saved progressions come along.** On first open, the instrument copies each
   progression in `chords_library_v1` into its library as a preset (open question 3), and
   says so once.
4. **ChordBuilder goes.** `/chordbuilder/` becomes a small page that sends you to the
   instrument, with a self-removing service worker. `webapp/chords-frontend/` is removed,
   along with everything in requirements 8 to 10.

## Out of scope

- **New things for the instrument from ChordBuilder:** tags, the Monitor strip, a tempo
  kept with each progression. The library's search already reads titles and descriptions,
  and an imported progression's tags go into its description. Anything more is a feature
  with its own plan.
- **The instrument's other June parts** (`PercEditor.jsx`, `controls.jsx`, its stylesheet
  beyond the cards, the opening groove defined once): rebuild D.
- **Every page in one theme:** rebuild E. This rebuild only gives the cards the theme.
- **How the engine voices chords:** it plays them as it does today. Voice leading is yours
  to shape.

## Questions, answered

Answered December 21, 2026:

1. A tapped chord plays **the engine's voicing**, as the patch's voicing setting says.
   Heard and kept the same day (step 0): with SATB a chord of five or more notes loses
   some, and dense sounds them all.
2. The per-chord modes and the loop **go**.
3. Saved progressions are **copied into the library once**, as recommended.
4. "Just chords" opens the instrument on its chord editor, **as recommended**.
5. `/chordbuilder/` leads to the instrument **for good**.

As first asked:


1. **What a tapped chord plays.** *(Musical, so step 0 lets you hear it first.)* Today
   ChordBuilder plays every chord in close position from middle C, so C major is C–E–G and
   a ninth chord is a tight cluster. The instrument would play it as its groove does: the
   engine's voicing, on the instrument's sound, held as a short strike.
   *Recommended: the engine's voicing,* so a chord sounds the same tapped as it does in
   the groove (`one-sound.md`). The cost is that it isn't the plain close position some
   people expect from a chord tool.
2. **ChordBuilder's per-chord modes** (strike, sustain, arpeggio) **and its loop.** They
   aren't in the token grammar, and nothing in the instrument plays that way; there, how
   chords play is set by the rack. *Recommended: they go.* A card plays a short strike,
   and the whole progression plays with the instrument's Play. The other choice is to
   keep them as ways of auditioning a card, which means a second way of playing chords
   beside the rack's.
3. **Progressions saved on the public site.** ChordBuilder and the instrument share an
   address (`galenspikes.github.io`), so the instrument can read what ChordBuilder saved in
   the same browser. *Recommended:* copy each one into the library once, as a preset with
   its chords, tempo, title and tags, the rest at home. Leave the old entries where they
   are, never deleted, and say on screen how many came over. A progression's
   per-chord modes don't come along if question 2 removes them.
4. **The home page's "Just chords: ChordBuilder" button** (twice, near the top and near the
   bottom). *Recommended:* "Just chords" opens the instrument on its chord editor, with the
   wording otherwise as it is. Since the home page is public, its preview picture gets
   retaken.
5. **How long `/chordbuilder/` keeps leading there.** *Recommended: for good.* It's one
   small page, and links to it are out in the world.
