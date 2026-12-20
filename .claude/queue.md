# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **Closing or reloading the page drops unsaved work** in the instrument without asking.
2. **Generate & Play can ignore a click.** The Song editor's button is greyed out while any
   take renders, so one that starts mid-click (a new take just before) swallows it. Fails
   "an edited song stays in the Song editor…" now and then when tests run in parallel.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
