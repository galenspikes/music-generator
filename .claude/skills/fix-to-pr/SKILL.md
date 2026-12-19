---
name: fix-to-pr
description: Take one item from the work queue (or a described bug) from reproduction to an open pull request. Use when the user says to move on to the next item, fix a queued bug, or approves a piece of work.
argument-hint: "[queue item or description]"
---

# Take a fix to a PR

Item: $ARGUMENTS (if empty, the first open one in `.claude/queue.md`).

The user approving the item covers everything below up to the open PR. Don't stop to ask
about committing or pushing. Do stop for a musical decision
(`.claude/rules/music-decisions.md`), or if the work turns out to be a new feature: that
needs a plan first.

1. **Start clean.** `git status`, `git fetch`, and a branch from `origin/main` named for
   what will be true afterwards (`saves-never-vanish`). Don't carry along or delete
   changes you didn't make. If the last PR isn't merged and this builds on it, say so.
2. **Reproduce it** the way a person would meet it: the real app, the CLI, the API. If it
   doesn't happen, say that and take it off the queue instead of fixing something else.
3. **Find the cause,** and look for the same mistake in the other app, the CLI and song files.
4. **Write the failing test, then the fix.** Prefer the fix that leaves less code.
5. **If any existing music could sound different,** use `hear-change`. If it does, wait
   for the user's answer before opening the PR.
6. **Update what describes it:** `docs/`, `webapp/README.md`, the grammar reference.
7. **Run `test-everything`.**
8. **Update `.claude/queue.md` in the same PR:** remove the item, add anything new you found.
9. **Commit, push, open the PR** with `gh pr create`. The title says what is now true, in
   plain words ("Saving never replaces something else, or loses it, without asking"). The
   body says what went wrong, what happens now, and how it was tested, including anything
   that didn't pass cleanly.
10. **Check the PR's checks** (`gh pr checks --watch`, in the background) and fix what fails.

Then give the user the link, what changed for someone using it, and what's next in the
queue. **Never merge.**
