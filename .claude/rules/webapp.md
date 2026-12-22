---
paths:
  - "webapp/**"
---

# Web app: look and behavior

**Who it's for:** musicians and composers making long, hypnotic music. A deep instrument
that rewards getting to know it, not a toy that has to impress in 30 seconds.

**Look**
- Dense, tactile and analog, like a hardware synth: u-he Bazille for density, the DM-1 for
  the drum grid. This is settled. No airy cards, no marketing-page styling.
- Controls stay visible and grouped by what they do. No simple/advanced switch. One that
  doesn't apply is greyed out, not hidden.
- Drums are edited on a step grid. Token text is how the engine writes them down, not the
  main way to edit them.
- Use the colors and sizes in `webapp/shared/theme.css` and the existing controls
  (`webapp/frontend/src/controls.jsx`) before making new ones.

**Behavior**
- Press play, it generates, it plays, stop is silence. Not an always-running transport.
- From "this sounds good" to saved is one step.
- Never lose work silently: don't replace a saved thing or drop unsaved edits without asking.
- What you open sounds the same whatever was open before.
- A song sounds in the instrument as it does rendered (`one-sound.md`). After touching
  playback, compare recordings of both.
- Failures and clamped values show on screen, not only in the console.

**Code**
- One app, the instrument (`webapp/frontend`), and one backend, `webapp/backend/app.py`.
  ChordBuilder is its chord editor's build mode now; `/chordbuilder/` only leads there.
  The backend runs in the page, in a Web Worker
  (`webapp/shared/browser-engine/`), on the public site and under `./start-webapp`
  alike. There is no server. All open tabs share one store.
- There are no frontend unit tests: cover a change in `webapp/e2e/tests/`. Rebuild the
  app first, because the tests drive the build, not the source.
- Playwright dismisses `confirm()` dialogs by itself. A test that discards edits needs a
  dialog handler.
