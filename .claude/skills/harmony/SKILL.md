---
name: harmony
description: Western harmony, from common practice to jazz, pop and non-functional, and how to spell and play each idea with this project's chords. Use when the user talks about chords, progressions, keys, cadences, modulation, altered or suspended chords, modes or a harmonic style, wants a progression suggested, changed or explained, or describes a song idea in harmonic terms.
argument-hint: "[a harmonic idea, style or progression]"
---

# Harmony

Idea: $ARGUMENTS

The user has a degree in composition. Talk as one musician to another: use the proper
term, skip the lesson, and spend the words on what the choice would sound like here.

1. **Read the page for the language being spoken:**
   - [functional.md](functional.md): tonic, predominant and dominant; cadences, sequences, modulation
   - [chromatic.md](chromatic.md): mixture, applied dominants, Neapolitan, augmented sixths, mediants
   - [jazz.md](jazz.md): ii–V–I, altered ninths, sus chords, substitutions, upper structures
   - [pop.md](pop.md): loops, pedals, color chords, blues, soul and rock
   - [non-functional.md](non-functional.md): modes, planing, quartal, symmetrical cycles, stasis
   - Lines, suspensions and counterpoint are in the `voice-leading` skill; sets, rows and
     clusters in `post-tonal`.
2. **Turn it into chords,** and check what really sounds before saying what it does:

   ```bash
   venv/bin/python .claude/skills/harmony/voices.py "G::sus4add7, G::7, C::maj7" "…"
   ```

3. **Say it in the user's terms,** with chord symbols first and tokens second: what the home
   is, how far this goes from it, what pulls back. Home here is a held Cmaj7
   (`docs/explanation/stasis-and-function.md`).
4. **Let them hear it** rather than arguing for it: sketches with `write-music`. Which
   harmony to use is theirs to decide.

## Words that mean two things

Ask which, if the music around it doesn't say. One question, with both as sounds.

| They say | It could be |
|---|---|
| suspension, sus | a dissonance held over from the chord before that **resolves** by step, or a sus chord that **stays** as a color |
| altered 9th | `G::7b9`, `G::7#9`, both (`G::7alt`), or the extension alone on a chord that isn't a dominant (`C::majadd#9`) |
| modal | one mode and no pull, or borrowing from a parallel mode |
| chromatic | chords from outside the key, or lines moving by semitone |
| dense | many notes in a chord (`voicing: dense`), or many things happening |
| unresolved | stops on a dissonance, or has no function to resolve |

## What the engine does to a chord

- **It plays four notes.** The bass, then the third and seventh, then color; the fifth and
  the root go first. So `G::7alt` sounds exactly like a 7♯9, and `G::13` has no 13th in it.
  `voicing: dense` plays every note, and gives up the four separate voices and their bass style.
- **It chooses the register,** nearest to the chord before, and the top voice never repeats
  a note. A voicing written by hand isn't possible; a top line is, as a song's `melody`.
- **It knows no key.** Nothing aims at a cadence; every chord is there because it was written.
- **Each token lasts one `chord_length`.** Hold one longer with `*N`: `C::maj7*4`.

## Chords without a name here

These spell exactly with a slash, shown on G or C. `voices.py` then counts the degrees from
the upper chord's root, not the bass.

| Chord | Write |
|---|---|
| G9sus4 | `D::min7/G` |
| G13sus4 | `F::maj7/G` |
| G7sus4(♭9) | `F::minadd6/G` |
| G7(♭9♭13) | `Ab::minadd6/G` |
| G7(♭5♭9) | `Db::7/G` |
| Cmaj7(♯5) | `E::maj/C` |
| Cmaj9(♯11), no third | `G::maj7/C` |
| Dm9(♭5) | `F::mmaj7/D` |

Others, like 7(♯9♭13), 13(♭9) and 6/9, have no exact spelling. Say so, and offer the nearest
or a new recipe. Adding one is the user's decision.
