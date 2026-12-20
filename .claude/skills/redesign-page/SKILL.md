---
name: redesign-page
description: Rework a page or screen by measuring it as a newcomer, making two working sketches to choose from, and building the one the user picks. Use when a page is too busy, unclear, out of date or ugly, or when asked to redesign, restyle or rethink the site, the docs' front page or a screen in the apps.
argument-hint: "[page or screen]"
allowed-tools: Bash(node .claude/skills/redesign-page/look.mjs *)
---

# Redesign a page

Page: $ARGUMENTS

Read `.claude/rules/public-pages.md` for the site and docs, `.claude/rules/webapp.md` for
the apps.

1. **Meet it as a newcomer.** `look.mjs` takes pictures and counts:

   ```bash
   node .claude/skills/redesign-page/look.mjs PICTURE_FOLDER site/index.html
   ```

   It takes files and addresses, at three widths, and prints how many words there are, how
   many screens down the first thing to press is and how many links come before it, and
   whether anything is wider than the screen. Look at the pictures too.
2. **List what it ought to say,** and mark what it says now, what's said elsewhere and
   what nowhere. Cut before adding.
3. **Make two sketches that differ in idea, not in color:** what the page is about, and
   what you do first. Real words, real sounds, links that work. One HTML file each in
   `output/<page>/`, which git ignores. Open them, say in a line what each is and which
   you'd pick, and **wait for the choice.**
4. **Build the pick,** and keep it as simple as the sketch. If it leaves out something
   that's on the page now, say what and where it went.
5. **Look again** at every width, with everything folded out. Press everything, twice and
   in a hurry. Try it with the sounds not loading: it has to say so.
6. **Cover it in `webapp/e2e/tests/`,** then carry on from step 6 of `fix-to-pr`.

## Easy to get wrong

- `<song-player>`'s `start()` does nothing until it `canPlay`; use `startWhenReady()`.
  `site/story.js` waits for it.
- Playwright looks inside components: `.play` also finds the MIDI player's own button.
- Opened as a file, a page can't load its sounds ("Failed to fetch"). To try them, run
  `node webapp/e2e/serve.mjs` (needs both apps built) and use `http://127.0.0.1:4173/`.
