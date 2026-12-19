# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **ChordBuilder playback.** A group at ×1, or emptied, is an error and nothing plays. Two
   taps on the arpeggio while sounds load start one that Stop can't end. Stop while loading
   doesn't stop. Bare chords are silent. Strike / Sustain / Arp isn't saved.
2. **Small web app fixes.** Clearing a number field stores 0. Clearing the drums stores an
   empty text. A failed delete or set-home only shows in the console.
3. **Closing or reloading the page drops unsaved work** in the instrument without asking.
4. **The welcome can be missed on a slow device** (from reading the code, not reproduced):
   it dismisses itself after 8 seconds, counted while the engine is still loading. Its
   browser test fails now and then when tests run in parallel, and passes alone.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
