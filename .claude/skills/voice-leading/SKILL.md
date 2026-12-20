---
name: voice-leading
description: Suspensions, anticipations, pedals, appoggiaturas, counterpoint and how individual lines move, and how to get each one out of this engine, by chance or exactly as written. Use when the user talks about suspensions, resolving, voices, lines, inner motion, counterpoint, imitation, or notes that hold, clash or delay.
argument-hint: "[what the voices should do]"
---

# Voice leading

Idea: $ARGUMENTS

How the voices move is the user's to shape (`.claude/rules/music-decisions.md`). Offer what a
line could do, as sound. Don't change how the engine leads voices to get it.

## A suspension, in three moments

**Prepared** as a consonance, **suspended** when the harmony moves under it, **resolved** by step,
nearly always down, on a weaker beat. Leave out the first and it's an appoggiatura; leave out
the last and it's a sus chord. The note it resolves to shouldn't already be sounding, except
in 9–8.

As two chords, one `chord_length` each:

| Suspension | Write | The line |
|---|---|---|
| 4–3 | `C::sus4, C::maj` | F → E |
| 4–3 in a dominant | `G::sus4add7, G::7` | C → B |
| 4–3 under a ♭9 | `F::minadd6/G, G::7b9` | C → B |
| 9–8 | `C::majadd9, C::maj` | D → C |
| 7–6 | `F::maj7, D:1:min` | E → D |
| 2–3, in the bass | `G::7/C, G::7/B` | C → B |
| ♭9–5, across the bar | `G::7b9, C::maj` | Ab → G |
| V over I: everything late | `G::7b9/C, C::min` | Ab → G |

**A chain** is each resolution preparing the next. Descending sevenths do it by themselves:
`D::min7, G::7, C::maj7, F::maj7`. **A retardation** resolves up: the B in `G::7/C, C::maj`.

## Three ways to get one here

1. **Two chords,** as above. Exact about which chord and when. Every voice strikes again, and the
   falling note may pass from one voice to another, which shows only if they have different
   instruments. Check with `venv/bin/python .claude/skills/harmony/voices.py "…"`.
2. **By chance:** `satb: counterpoint` and `counterpoint: { suspension_prob: 0.6 }`. Each voice, at
   each chord change, may hold its old note and leave it late. Really held, not struck again.
   You set how often, not which voice or where. Fewer, longer chords make it audible.
3. **As the melody,** for one exact line: a song's `melody` ignores the chord changes, so a
   note can last across one. With `key: C` and `chord_length: h`, `melody: "w.1' h7"` over
   `keys: "F::maj*2, G::sus4, G::maj"` holds a C into the G chord and lets it fall to B. Only
   the top voice can do this.

## The other dissonances

| Kind | It is | Here |
|---|---|---|
| Passing, neighbor | between or around chord tones, by step | `satb: counterpoint`; `bass: { style: walking }` |
| Appoggiatura | a leap onto a strong beat, then a step | `melody` |
| Anticipation | the next chord's note, early | `anticipation_prob` |
| Pedal | stays while everything leaves | a slash bass: `F::maj/C, G::7/C` |
| Cross relation | B and B♭ in different voices | `G::7#9`, `C::split3` |

## Counterpoint

- Contrary motion makes lines sound separate, parallel thirds and sixths make them one, and
  parallel fifths and octaves make a voice disappear.
- A line is remembered by its top and its bottom. One high point per phrase.
- Strict imitation, canon and fugue need each voice written, and the engine can write only
  the top one. `lead` answers a motif with inversions and sequences, on a fifth line of its own.

## How this engine leads

- The top voice never repeats a note. If only the same note would do, it steps away, sometimes
  off the chord. Nothing holds still on top except a `melody` or a repeated chord.
- The top line prefers thirds and sevenths; the inner voices fill in, and can cross.
- `satb: static` voices a repeated chord once. `block` wanders on purpose.
- `voicing: dense` has no voice leading at all.
