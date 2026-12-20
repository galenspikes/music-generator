# Work queue

Top first, one small PR each. The `fix-to-pr` skill takes items from here; a PR removes
its own item and adds what it finds. Everything listed was reproduced unless it says not.

1. **Know how much it's used** (plan approved). GoatCounter on the live site only: visits,
   and played, saved and downloaded a MIDI. Only the page and the action are sent, never
   music, titles or settings, and the footer says so. The user can leave themselves out.
   A "tell me what you made" link to GitHub Discussions. Needs the user's GoatCounter account.
2. **The drum grid misreads patterns that aren't all one step long.** It puts each token on
   the next step whatever its length, so the starting groove (quarters and eighths) shows its
   hits a sixteenth apart, and one click there rewrites it to that rhythm.
3. **Audit the command line and audio rendering** the way saving and ChordBuilder were.

## Waiting for the user

Don't start these, and don't bring them up as the next step.

- Parts that respond to each other, and a model of tonal distance
- Lead-sheet import, shelved in `beta/leadsheet/`. It needs a plan first; the questions to
  settle are in its README.
- An article or a paper on the idea behind it, for the generative music community
