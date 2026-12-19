# Lead-sheet import (shelved)

Reads the chords and form off a lead-sheet PDF and turns them into a song file.

**Status: shelved in December 2026.** It was in the web app from July to December 2026.
Nothing in the app, the command line or the public site uses it now. It needs a plan
before any more work, and starting over is an option. Until then, nothing outside this
folder may import it (`tests/test_architecture.py` checks), and nothing here is
maintained: CI doesn't run its tests.

## What's here

| File | What it does |
|---|---|
| `extract.py` | PDF → chart: finds the title, tempo, sections, bars and chord symbols from the text in the PDF. Scans and photos have no text, so they don't work. |
| `chart.py` | Chart → song file: turns each chord symbol (`F#m7b5`) into a token (`F#::m7b5`), and transposes. |
| `api.py` | Two endpoints: upload a PDF, and rebuild the song after edits to the chart. |
| `LeadSheetImport.jsx`, `.css` | The upload box and chart editor that were in the Library tab. |
| `tests/` | Tests for the three Python files. They cover what worked, not the problems below. |
| `how-to.md` | Using it by hand, with Claude reading the page in place of `extract.py`. |
| `plan-2026-07.md` | The first plan, kept as a record. |

## What's wrong with it

Each of these was reproduced in December 2026.

**It loses music without saying so**
- One chord it can't read drops that whole line of the chart, with no warning.
- Barlines written against the chords (`|C |G7|`) also drop the line.
- `C9sus4` loses its 9th.

**It plays the wrong rhythm**
- Bars with 3, 5, 6 or 7 chords: every chord becomes an eighth note, so the bar comes
  out short. Only 1, 2, 4 and 8 chords fill a bar.
- A section where some bars have one chord and others two is refused.

**It stops**
- One `C6/9` fails the whole PDF: the slash is read as a bass note.
- A double flat (`Bbb7`) makes a song that won't play.

**It doesn't know these spellings:** `C69`, `Cmaj7#11`, `C7(b9)`, `Co7`, `C+7`, `Cmaj13`,
`C13sus4`, `N.C.` (no chord) and `%` (repeat the bar).

## Questions to settle in the plan

1. **What is it for?** Getting a tune into the instrument to play with, transcribing
   faithfully, or building up a library?
2. **What goes in?** PDFs made by notation software, scans, phone photos, pasted text such
   as `| Cm7 F7 | Bbmaj7 |`, or files from other apps? Pasted text avoids reading PDFs
   altogether, which is where much of this goes wrong.
3. **What has to come across?** Only chords and sections, or also repeats, first and second
   endings, codas, time signatures other than 4/4, the key, the melody?
4. **What happens when it isn't sure?** Stop, leave a marked gap, or guess and flag it?
5. **How much fixing is acceptable afterwards,** and where: a chart editor, the Song
   editor, or the text?
6. **Does it have to run in the browser** like the rest of the public site? That rules out
   most ways of reading scans without sending them to an outside service.
7. **Which charts prove it works?** Five to ten real ones, with the right answer written
   out by hand, would settle most arguments. They can't be committed if they're copyrighted.
8. **Keep or restart?** The chord-symbol table in `chart.py` is probably worth keeping
   either way. A song section has one chord length, which is behind the rhythm problems,
   so the answer to 3 decides whether the song format has to change too.

## Running it

From the repository root:

```bash
venv/bin/pip install -r beta/leadsheet/requirements.txt
venv/bin/python -m pytest beta/leadsheet
```

**To put it back in the app:** include `api.router` in `webapp/backend/app.py`, render
`LeadSheetImport` in the Library tab with its styles, and add `python-multipart` and
`pdfminer.six` to `requirements.txt` and `webapp/shared/browser-engine/build_engine.py`. The
pull request that shelved it shows every place it touched.

**To drop it:** delete this folder, and the links to it that `grep -rn beta/leadsheet` finds.
