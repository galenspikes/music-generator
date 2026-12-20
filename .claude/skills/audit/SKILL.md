---
name: audit
description: Go through one area of the project the way a person would use it and turn what's wrong into a ranked, reproduced queue, without fixing anything yet. Use when asked to audit, check over, try out or find what's wrong with a part of the project, such as the CLI, saving, the docs or the home page.
argument-hint: "[area]"
---

# Audit

Area: $ARGUMENTS

An audit finds and ranks. It doesn't fix: each finding becomes its own small PR later.

1. **Say what "as it should" means here,** in a few lines, from the rules in
   `.claude/rules/` and what the docs promise. That's what you measure against.
2. **Use it, don't read it.** The real app, the real command, a fresh copy of the
   repository. Go through it as two people: someone new, and someone who pushes it (empty,
   huge, misspelled, twice in a row, two tabs, a phone, offline).
3. **Compare places that should agree:** CLI and web, the two apps, what was saved and
   what opens, the stems and the mix, the docs and the program.
4. **Measure what can be measured:** how many, how long, how loud, how far down the page.
5. **Reproduce each finding** from a clean start before writing it down, and look for the
   same mistake elsewhere. Say which ones you only read in the code.
6. **Rank by what it costs the person using it:** lost work and wrong sound first, then
   things that stop them, then things that mislead, then untidiness.

Keep test scripts to about a minute, with a short timeout, and run them side by side.
Delete them afterwards; stop only what you started.

## Report

- What you checked and how, and what works. "Nothing wrong with the stems" is a result.
- The findings, most costly first: what someone does, what happens, what should.
- Anything where the fix changes how music sounds goes under "Waiting for the user".

Put the findings in `.claude/queue.md` in a PR of their own, and say which you'd do first.
If you said something wrong earlier in the audit, correct it there too.
