---
description: How to add a drum groove, on the step grid or in drum letters, and fills that break into it now and then, in the instrument or on the command line.
---

# How to build percussion patterns

*Goal: add a drum groove to home, which has none, and fills that break it up now and then.
In the instrument first; the [command line](#on-the-command-line) is at the end.*

## In the instrument

The drums are the **Drums** module, on the **Editor** tab, beside the chords; the small
**Drums** module under it shapes how they're played. The groove is **Drums › Pattern**:
you can tap it on a step grid (**grid**) or type it (**code**).

### Tap it on the grid

![The step grid: eight eighth-note steps, with kick, snare and closed hi-hat tapped in](pictures/drum-grid.png)

**Pattern** opens on the grid. Each row is a drum, named as the drum map has it: Bass Drum 1 (the kick),
Acoustic Snare, Closed Hi-Hat, Open Hi-Hat, Hand Clap, Ride Cymbal 1, Low Tom and Cowbell.
Any other drum in the pattern gets a row too. Tap a step to put a hit there, and again to
take it away. Under the grid, each step's drums are named in order.

- **steps** sets how many steps the pattern has: **8**, **16** or **32**.
- **grid** sets how long each step is: an **8th**, a **16th** or a **32nd**. A length the
  pattern's hits fall between is greyed out.
- **clear** empties the pattern.

At home the pattern is empty, so the grid starts at 16 sixteenth notes: one bar of 4/4.

**The home page's beat, on the grid.** Press **8th** and **8**: eight eighth
notes, one bar. Tap Bass Drum 1 on steps 1 and 5, Acoustic Snare on 3 and 7, and Closed
Hi-Hat on 2, 4, 5, 6 and 8. **code** now reads `eb, eg, ec, eg, ebg, eg, ec, eg`: that is the
home page's third stop.

### Or type it

Press **code** and type the pattern; it takes effect when you press Enter or click away.
Each step is a length and the drums that sound on it, separated by commas:

| You write | You get |
|---|---|
| `qb` | a quarter note of kick |
| `ebg` | an eighth of kick and closed hi-hat together |
| `er` | an eighth's rest |
| `qc[vel+10]` | a snare, harder than the rest |
| `qg[prob0.5]` | a hi-hat that plays half the time |
| `qc[flam0.1]` | a snare, and a softer second hit a tenth of a beat after it |
| `qb*4` | four quarters of kick |
| `[eb, eg]*2` | kick, hi-hat, kick, hi-hat |
| `[eb, eb, eb]=q` | three kicks in the time of a quarter: a triplet |
| `[ec, ec, ec, ec, ec]=h` | five snares across a half note |

The lengths are `w`, `h`, `q`, `e`, `s` and `t`, from a whole note to a 32nd; eight `e` steps
make a bar of 4/4. **? letters** shows what each letter plays, and **syntax ↗** opens the
full [percussion grammar](../reference/token-grammar.md). The grid keeps whatever you
write in brackets: a step's accent, chance or flam stays when you tap around it.

`*N` repeats a step or a group, and `=` fits a group to a length, as a tuplet. Its hits
play where they fall, exactly, and swing leaves them there. The grid only draws steps on
its own lengths, so a pattern with repeats, groups or tuplets stays in its written form:
**grid** shows it as text, says it can't draw it, and never rewrites it. Change it in
**code**.

### Or choose one from the library

Above the grid, **Pattern** has three sources: **pattern**, the one you write; **library
groove**; and **stages** ([below](#a-groove-that-changes-as-it-goes)). The lit one plays.
**library groove** chooses a ready-made groove from the percussion library, listed with
the tempos it suits: rock, blues, jazz, funk and more. It brings its own fills with it.
Choosing **pattern** again goes back to yours, which was kept.

### Fills

A groove that never changes is hypnotic; fills are how it takes a breath.

- **Drums › Fills** holds fill patterns. **+ motif** adds one, and each has its own
  **code** and **grid**, like **Pattern**. **+ fills from a groove…** adds a library
  groove's fills to the list; **×** takes them out again.
- **Fill rate**, in the small **Drums** module, sets how often a fill replaces the groove:
  0 never, about 0.05 rarely, 0.4 busily, 1 all the time.

### Feel

- **Drums › Ghosts** puts quiet ghost notes on empty sixteenths, on the drum
  **Ghost drum** names (`c`, the snare, to start with).
- **Drums › Pocket** lays a drum back behind the beat: `c:0.03` for a laid-back snare.
- **Drums › Touch** strikes the drums evenly (`uniform`), at random, or with a drummer's
  small variations (`human`): a little more on each beat, and no beat stronger than another.
  Where the strong beats fall is yours to write, with `[vel+N]`. **Feel › Swing** delays
  the off-beats.
- **Feel**'s buttons set the ghosts, the pocket, swing and whether the bass locks to
  the kick in one press: `tight`, `laidback`, `swing` or `funk`. Turn any of them
  afterwards; the feel they match stays lit
  ([the controls](../reference/instrument-controls.md#feel)).

### A groove that changes as it goes

**Pattern**'s **stages** play one groove after another: each stage is how many beats it
lasts, then its groove and fills, as in `16:sg,sg,sbg,sg|qb,er,qc,er`, or `16:@funk:4/4:med`
for a library groove. Choosing **stages** starts them with your pattern as the first.
Beside **Drums › Fill rate** are a **start** and an **end** dial: turn either and the fill
rate ramps from one to the other across the take, so fills come more often, or less, as
it goes; **×** makes it one rate again.

The switch on the **Drums** module silences the drums, whatever else is set.

## On the command line

`--perc-main` takes the same pattern:

```bash
venv/bin/python music_generator.py \
  --keys "C::min9" --seconds 30 --out groove \
  --perc-main "qb, eg, qc, eg, qb, eg, qc, eg"
#            kick  hat snare hat ...
```

Fills are `--perc-interrupters`, one pattern each, and `--perc-fill-rate`:

```bash
--perc-main "eg,eg,eg,eg,eg,eg,eg,eg" \
--perc-interrupters "qc,qc,sd,sd,qc" "eb,eb,qi" \
--perc-fill-rate 0.2
```

Every control above has a flag: the library groove is `--perc-main-key`, the stages
`--perc-stages`, a fill-rate ramp `--perc-fill-rate 0.1:0.6`, the ghosts `--perc-ghost-rate`, the
drums' touch `--velocity-mode-drums`, and fills from a groove `--perc-interrupter-keys`.
Each control's **?** gives its flag and its name in a song file, and so does
[the instrument's controls](../reference/instrument-controls.md).

## See also
[Percussion letter map](../reference/percussion-letters.md) ·
[Percussion grammar](../reference/token-grammar.md) ·
[How percussion works](../explanation/how-percussion-works.md) ·
[ADR-0006 (interrupters)](../explanation/decisions/0006-interrupters.md)
