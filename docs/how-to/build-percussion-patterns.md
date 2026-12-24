# How to build percussion patterns

*Goal: add a drum groove to home, which has none, and fills that break it up now and then.
In the instrument first; the [command line](#on-the-command-line) is at the end.*

## In the instrument

The drums are the **Percussion** group, on the **Editor** tab. The groove is
**Percussion › perc main**; you can tap it on a step grid (**grid**) or type it (**code**).

### Tap it on the grid

![The step grid: eight eighth-note steps, with kick, snare and closed hi-hat tapped in](pictures/drum-grid.png)

Press **grid**. Each row is a drum, named as the drum map has it: Bass Drum 1 (the kick),
Acoustic Snare, Closed Hi-Hat, Open Hi-Hat, Hand Clap, Ride Cymbal 1, Low Tom and Cowbell.
Any other drum in the pattern gets a row too. Tap a step to put a hit there, and again to
take it away. Under the grid, each step's drums are named in order.

- **steps** sets how many steps the pattern has: **8**, **16** or **32**.
- **grid** sets how long each step is: an **8th**, a **16th** or a **32nd**. A length the
  pattern's hits fall between is greyed out.
- **clear** empties the pattern.

At home the pattern is empty, so the grid starts at 16 sixteenth notes: one bar of 4/4.

**The home page's beat, on the grid.** Press **grid**, then **8th** and **8**: eight eighth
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
| `qc[flam0.1]` | a snare with a grace note just before it |

The lengths are `w`, `h`, `q`, `e`, `s` and `t`, from a whole note to a 32nd; eight `e` steps
make a bar of 4/4. **? letters** shows what each letter plays, and **syntax ↗** opens the
full [percussion grammar](../reference/token-grammar.md). The grid keeps whatever you
write in brackets: a step's accent, chance or flam stays when you tap around it.

### Or choose one from the library

**Percussion › perc main key** chooses a ready-made groove from the percussion library,
listed with the tempos it suits: rock, blues, jazz, funk and more. It plays in place of
**perc main**, and brings its own fills with it.

### Fills

A groove that never changes is hypnotic; fills are how it takes a breath.

- **Percussion › perc interrupters** holds fill patterns. **+ motif** adds one, and each has
  its own **code** and **grid**, like **perc main**.
- **Percussion › perc fill rate** sets how often a fill replaces the groove: 0 never, about
  0.05 rarely, 0.4 busily, 1 all the time.
- **Percussion › perc intr keys** adds the fills of library grooves you tap.

### Feel

- **Percussion › perc ghost rate** puts quiet ghost notes on empty sixteenths, on the drum
  **Percussion › perc ghost note** names (`c`, the snare, to start with).
- **Percussion › perc pocket** lays a drum back behind the beat: `c:0.03` for a laid-back
  snare.
- **Dynamics › velocity mode drums** strikes the drums evenly (`uniform`), at random, or
  with a drummer's small variations (`human`). **Dynamics › swing** delays the off-beats.
- **Dynamics › feel** sets the ghost rate, the pocket, swing and whether the bass locks to
  the kick in one press: `tight`, `laidback`, `swing` or `funk`. Turn any of them
  afterwards; the feel they match stays lit
  ([the controls](../reference/instrument-controls.md#feel)).

### A groove that changes as it goes

**Percussion › perc stages** plays one groove after another: each stage is how many beats it
lasts, then its groove and fills, as in `16:sh,sh,skh,sh|qk,er,qs,er`, or `16:@funk:4/4:med`
for a library groove. Stages replace **perc main** and **perc main key**.
**Percussion › perc fill curve** ramps the fill rate across them, as in `0:0.5`.

**Percussion › no perc** silences the drums, whatever else is set.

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

Every control above has a flag, nearly always its name with dashes: `--perc-main-key`,
`--perc-stages`, `--perc-fill-curve`, `--velocity-mode-drums`. **perc intr keys** is
`--perc-interrupter-keys`. [The instrument's controls](../reference/instrument-controls.md)
gives each one's flag.

## See also
[Percussion letter map](../reference/percussion-letters.md) ·
[Percussion grammar](../reference/token-grammar.md) ·
[How percussion works](../explanation/how-percussion-works.md) ·
[ADR-0006 (interrupters)](../explanation/decisions/0006-interrupters.md)
