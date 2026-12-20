---
name: post-tonal
description: Atonality, pitch-class sets, twelve-tone rows and serialism, clusters, spectral, minimalist, aleatoric and other avant-garde techniques, and which of them this engine can play. Use when the user mentions rows, sets, serial or twelve-tone writing, clusters, atonal or avant-garde music, or composers such as Schoenberg, Webern, Boulez, Ligeti, Messiaen, Cage or Reich.
argument-hint: "[technique, row or composer]"
---

# Post-tonal

Idea: $ARGUMENTS

Without a home, what carries the piece has to be said out loud: an interval, a row, a
density, a process. Ask what the ear should follow before choosing notes.

## Twelve-tone and serial

```bash
venv/bin/python .claude/skills/post-tonal/rows.py "Bb E Gb Eb F A D Db G Ab B C"
```

prints P, I, R and RI, as notes and as `melody` tokens for a section with `key: C` and
`mode: major`, and names the three- and four-note chords in the row that the engine can play.
(That row is Schoenberg's Op. 31.)

- **P** is the row, **I** turns its intervals upside down, **R** and **RI** go backwards, each from
  any of twelve notes: 48 forms in all.
- **A row isn't a tune.** Its octaves, rhythm and repeated notes are the composing. Webern builds
  one from three related notes, Berg hides triads in his, Schoenberg pairs halves that add
  up to twelve.
- **Total serialism** also orders durations, loudness and attack. Durations can be written
  out by hand; loudness per note can't, except for the drums (`[vel+10]`).

Only one exact line is possible, the `melody`. Two row forms against each other aren't. Put the
row on top and chords from it underneath, or share it out between the tune and the harmony.

## Sets

Name a sonority by its content. `tools/pcset.py` computes it, and `docs/reference/chord-recipes.md`
lists it for every chord here. Useful ones:

| Set | Write | Sound |
|---|---|---|
| 3-5 (016) | inside `C::petrushka` | Webern, Schoenberg: the tritone and the semitone |
| 4-18 (0147) | `C::petrushka` | a major triad with a semitone stuck to it |
| 3-12 (048) | `C::aug` | symmetrical, floating |
| 4-28 (0369) | `C::dim7` | symmetrical, turning |
| 6-34 (013579) | `C::mystic` | Scriabin: almost whole-tone |
| 6-35 (02468t) | `C::whole_tone` | no direction at all |
| 3-1 to 5-1 | `C::tone_cluster_3`, `C::tone_cluster_5` | clusters |

Four voices thin out anything over four notes, so use `voicing: dense` for clusters, the mystic
chord and Messiaen's.

## Other ways of going on without a key

| Way | Think of | Here |
|---|---|---|
| Free atonality | Schoenberg Op. 11, Berg | chords sharing one interval; `melody` with accidentals |
| Clusters and texture | Ligeti, Penderecki, Cowell | `dense` with clusters, slow `chord_length`, strings |
| Limited modes | Messiaen | `C::messiaen_dom`, `C::dim7`: scales that run out of transpositions |
| Process and phase | Reich, Glass, Riley | long repeats with one thing changing: `perc.stages`, `fill_curve` |
| Chance | Cage, Brown | `--random-roots`, `[prob0.5]` hits, a new seed. A seed fixes the result |
| Stochastic | Xenakis | densities, not notes: fill rates that climb |
| Spectral | Grisey, Murail | `C::messiaen_resonance` for a taste; there are no quarter tones |
| Stasis | Feldman, Young | `*N` and very long sections; soft `dynamics` |
| Collage | Berio, Zorn | sections that don't prepare each other: hard cuts |

Home still works as an idea: Cmaj7 as the one consonance in the piece is a stronger
arrival than any cadence.
