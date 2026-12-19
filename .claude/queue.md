# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **Closing or reloading the page drops unsaved work** in the instrument without asking.
2. **The welcome can be missed on a slow device** (from reading the code, not reproduced):
   it dismisses itself after 8 seconds, counted while the engine is still loading. Its
   browser test fails now and then when tests run in parallel, and passes alone.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
