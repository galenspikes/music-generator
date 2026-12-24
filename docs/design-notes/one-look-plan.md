# Rebuild E: one look (plan)

Rebuild E of the [foundations survey](foundations-survey.md). Written December 22, 2026,
and approved the same day with the answers below.

## What it's for

The look is settled (`.claude/rules/webapp.md`): dense, tactile and analog, like a hardware
synth. What isn't settled is where it's written down. `webapp/shared/theme.css` was meant
to be the one palette, but nothing reads it now that ChordBuilder is gone. Each page keeps
its own copy instead, and writes more colors in place. This rebuild changes where the look
comes from, not what it is. Anything that moves on screen is shown before and after first.

Measured on `main` after #133:

| What | Where | What's wrong |
|---|---|---|
| The palette | `webapp/shared/theme.css` | Nothing reads it. Its header still describes "the standalone Chord Recipes app". |
| Four copies of it | the instrument (`styles.css`), the home page (`site/style.css`), the chord reference (`site/_chords.css`), `theme.css` | Mostly the same values under different names: the instrument says `--text` and `--accent` where the others say `--ink` and `--amber`. They disagree on one color: the instrument's line is `#262c38`, the home page's `#2a2f36`. Five colors exist only in the instrument (`--panel`, `--panel-hi`, `--slot`, `--line-hi`, `--muted`), one only on the home page (`--ink-2`). |
| Colors written in place | `styles.css` | 64 color codes (21 different) and 38 `rgba()` (28 different) outside its palette. Some are near-copies of a palette color: error text is `#ff8f8f` and `#ff6b6b` beside the palette's red `#ff6a4d`. |
| | `site/_chords.css` | 45 color codes (33 different) and 46 `rgba()` (25 different). |
| | `site/style.css` | 5 and 5. |
| The rack's module colors | `EditorRack.jsx`, `GROUP_ACCENT` | Nine colors written in JavaScript, not in any stylesheet. |
| Fonts | the instrument | It names IBM Plex but never loads it, so most people see their system's fonts (measured: not loaded at `/app/`). The home page and the chord reference load it from Google Fonts. |
| The docs | `mkdocs.yml` | Material's default look: light or dark by the system's setting, indigo, and Roboto from Google Fonts. Nothing of the instrument. The queue's item 2 lists this under rebuild F; it belongs here. |

`site/chordbuilder/` (the redirect) uses the home page's stylesheet, and the piano roll
already reads its colors from the stylesheet, so neither needs work of its own. The
rebuild D plan said five `lamp-*` styles were unused: they're used (`Topbar.jsx` builds
the class name), and they stay.

## Requirements

1. **One palette, in one file.** `webapp/shared/theme.css` holds every color and the
   fonts, each under one name. Where the copies disagree, one value wins (question 1).
   Page stylesheets give colors a role (`--accent: var(--amber)`), but they don't define
   any color.
2. **Every page reads it.** The instrument imports it. The home page and the redirect
   link it: Pages publishes it at `/theme.css`, and `./start-webapp` serves it there too.
   The chord reference is generated as one self-contained file, so `make chords` writes
   the theme into it.
3. **No colors written in place.** A color in a stylesheet or a component is a name from
   the theme, the rack's module colors included. Black and white at some opacity, for
   shadows and highlights, are the exception. A near-copy of a theme color becomes that
   color (question 4).
4. **The same fonts everywhere,** loaded the same way on every page (question 2).
5. **The docs wear the theme:** its colors and fonts, through Material's own settings and
   one small stylesheet that reads `theme.css` (question 3).
6. **What moves is seen first.** Before each PR that changes how a page looks opens, a
   local page shows screenshots of every changed page, before and after. The pictures
   other sites show (`site/assets/previews/`) are retaken if their page changed.
7. **A test keeps it so:** no stylesheet but `theme.css` defines a color, and no color is
   written in place (with the black-and-white exception). It names the file and the line.

## The PRs

1. **One palette, read everywhere.** `theme.css` gets every color, under one name each.
   The instrument, the home page, the redirect and the chord reference read it and drop
   their copies. The fonts load the same way everywhere. Nothing else should move: you
   see the screenshots first.
   *In review.* The fonts are ten Latin woff2 files (204 KB in all); a page downloads
   only the ones it uses.
2. **Colors become names.** Every color written in place in the instrument, the home
   page and the chord reference, and the module colors in `EditorRack.jsx`, become theme
   names. Near-copies fold into their theme color, shown side by side first. Then the
   test of requirement 7.
3. **The docs wear the theme.** Material's dark scheme, the theme's colors and fonts,
   and a header like the site's. You see screenshots first.

## Out of scope

- **Layout and controls.** The look is settled. A page that needs rethinking goes
  through the `redesign-page` skill, on its own.
- **What the docs say:** rebuild F.
- **Moving the docs off Material.** Its build says it reaches end of life on May 5, 2027,
  with Zensical as its successor. Theming it is a small stylesheet and a few settings,
  which a move would carry along. Whether and when to move is a question for rebuild F.
- **A light version of the instrument or the site.**
- **The player and the SoundFont:** sound, not look.

## Questions, answered

Answered December 22, 2026:

1. Where the copies disagree, **the instrument's values win**.
2. The fonts are **a copy of IBM Plex in the repository**.
3. The docs are **dark only**.
4. Near-copies **fold into the theme color** they're close to.

As first asked:

1. **Where the copies disagree, which value wins?** Only the line color differs: the
   instrument's `#262c38` (slightly blue) against the home page's `#2a2f36` (grey). The
   instrument also has a slightly blue set of panel and field colors that the other pages
   don't use. Options: (a) the instrument's values win, so the instrument doesn't change
   and the home page's lines turn very slightly blue; (b) the home page's grey wins, and
   the instrument's lines turn grey. *Recommended: (a).* The instrument is where people
   spend their time, and the change on the home page is hard to see.
2. **Where do the fonts come from?** Options: (a) a copy of IBM Plex in the repository
   (it's under the Open Font License), loaded by every page, so nothing is fetched from
   Google; (b) Google Fonts on every page, as the home page does now. Either way, the
   instrument starts showing Plex where most people see system fonts today. *Recommended:
   (a).* One copy for every page, no request to another company on each visit, and it
   still works where Google is blocked. The files are a first-visit download either way;
   I'll measure their size in the PR.
3. **The docs: dark only, or keep the light mode?** Options: (a) dark only, in the
   theme's colors, like every other page; (b) dark in the theme's colors, plus a light
   mode, which means a second, light palette to keep up. *Recommended: (a).* One look,
   and one palette to maintain.
4. **Near-copies of a theme color.** Some colors in place are a shade off a theme color
   (error text `#ff8f8f` and `#ff6b6b` beside the red `#ff6a4d`). Options: (a) each
   becomes the theme color it's close to, which you see side by side first; (b) each
   becomes a theme color of its own, so nothing moves, and the theme grows. *Recommended:
   (a),* except where a shade has a job (a dimmer text for errors on a dark field, say),
   which gets a name. The rack's nine module colors are deliberate, and they keep their
   values under theme names either way.
