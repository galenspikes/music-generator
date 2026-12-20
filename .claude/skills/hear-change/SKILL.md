---
name: hear-change
description: Make a local page with audio players to compare how music sounded before a change and after it, or to choose between sketches. Use before any change that could alter how an existing song, preset or groove sounds, and whenever the user should judge something by ear.
argument-hint: "[what changed, or what to compare]"
allowed-tools: Bash(venv/bin/python .claude/skills/hear-change/listen.py *)
---

# Hear a change

1. Write a takes file in the scratchpad. `spec` uses the CLI's flag names with underscores
   (`musicgen/settings.py`), or `song` with a song file:

   ```json
   {"title": "Bass rests with the chords",
    "takes": [
      {"name": "A whole song",
       "listen_for": "The bass stops with the chords at the end of each section.",
       "spec": {"song": "tests/songs/tune.yml"}},
      {"name": "Plain groove",
       "listen_for": "Nothing should differ here.",
       "spec": {"keys": "C::maj7, A::min9", "seconds": 16, "perc_main": "qb, eg, qc, eg"}}]}
   ```

2. Run it. It opens the page in the browser; nothing is published.

   ```bash
   venv/bin/python .claude/skills/hear-change/listen.py takes.json --before origin/main
   ```

   `--before` is any commit. It renders with that version's engine, songs and library, and
   with the same seed as now. The "after" side is the working tree, committed or not.
   Leave `--before` out to play each take once, for choosing between sketches.

3. Read what it prints: which parts changed, by how many notes, and from which beat. If
   something you meant to leave alone changed, fix that before asking anyone to listen.

**Choosing takes:** three to five. One where the change is obvious, one or two songs or
grooves it touches, and one that shouldn't change. Keep grooves under 30 seconds.

**Writing `listen_for`:** one line a musician can act on: which part, where, what
differs. Not the code.

**Then** tell the user what differs, which you'd choose, and ask. "Identical" means the
MIDI is the same, so there's nothing to judge: say so and skip the question.

**This page isn't what the public hears.** The web instrument has its own player and sounds,
so a change to its playback doesn't show up here, and a song can sound quite different there.
Before something goes into `songs/`, the library or the defaults, have the user hear it in
the app too, and say that's what they're hearing.
