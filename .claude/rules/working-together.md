# How we work

- **Queue.** `.claude/queue.md` is the work queue. `notes/design-notes/roadmap-phase2.md` is
  a list of ideas, not the queue: don't propose features from it. The user prefers
  making what exists work, and keeping the code clean and easy to extend, over new features.
- **One item, one small PR**, on its own branch from an up-to-date `main`.
- **Once the user has approved an item, carry it through without asking again:** build it,
  test it, commit, push, open the PR. **Never merge.** The user merges: whatever is on
  `main` goes out in that night's build of the public site (`pages.yml`, only if CI passes).
- **Development is local.** Work on the user's Mac and listen through `./start-webapp`,
  which says "Development build" in its footers. The public site names its nightly there.
- **New features need a short written plan first, approved before any code:** what it's
  for, requirements, what's out of scope, open questions. Fixes and cleanup don't.
- **Reproduce a bug before fixing it,** and leave a test that fails without the fix.
- **Report results as they are.** A test that failed and then passed alone is not a clean
  pass: say so. Bugs found along the way go in the queue, not in the current PR.
- **Nobody depends on this project yet.** Remove old paths; no compatibility layers,
  re-exports or deprecation steps.
- **Look inside a file you didn't create before deleting it.** If it holds anything the
  user hasn't mentioned, ask.
- This repository is public. Personal notes, generated output (`output/`) and SoundFonts
  are never committed.
