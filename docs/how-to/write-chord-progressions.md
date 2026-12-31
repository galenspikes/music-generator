---
description: How to write your own chords, how long each lasts and how often the chart repeats, in the instrument or on the command line.
---

# How to write chord progressions

*Goal: put your own chords in place of home's one Cmaj7, and choose how long each lasts
and how often the chart repeats. In the instrument first; the
[command line](#on-the-command-line) is at the end.*

## In the instrument

The chords are **Chords › Chart**, on the **Editor** tab, at the top left. You can tap them together as
cards (**build**) or type them (**code**); both edit the same chart.

### Build it from cards

![The chord cards for the home page's chords, Cmaj7, Amin9, Dmin7 and G13, with the strip of what plays below them](pictures/chord-cards.png)

Press **build**. At home the chart is empty, so there are no cards yet: **+ chord** adds
one, holding Cmaj7. Each card has:

- **▸**, which plays the chord as the patch voices it, with its instrument.
- **Root**: tap it and choose one of the twelve notes.
- **Quality**: tap it for every chord recipe, by family, each with its notes. Type in
  **search…** to find one (`min9`, `quartal`, `sus`). **(bare)** leaves the chord to
  **Chords › Families** ([below](#let-the-engine-choose)); **(bare minor)** does too, and
  they choose a minor one.
- **Inv**: **root** position, or which chord tone is lowest (**1** is the first inversion).
- **Bass**: a note under the chord, a chord tone or not, for a slash chord or a pedal.
  **—** is none.
- **×**: how many times in a row it plays.
- **↑ ↓** move the card, and **×** at its top right removes it.

**+ group** adds a group card: the chords in it play in order and the group repeats, two
times to start with. **+ chord to group** adds a chord inside it.

Under the cards, **plays** names the chords in order and counts them. Hold the pointer over
one to see its notes.

The dice rerolls: a card's root and quality, a group's chords, or, beside **+ group**, every
chord. Each dice is locked so a stray tap can't replace chords you like. Tap the lock to
open it, then the dice.

**The home page's chords, as cards.** Press **+ chord** four times. Leave the first card at
Cmaj7; make the second **Root** A, **Quality** min9; the third D, min7; the fourth G, 13.
**code** now reads `C::maj7, A::min9, D::min7, G::13`. Then set **Chords › Chord length** to
**w**, so each chord lasts a whole note, four beats: that is the home page's second stop.

### Or type it

Press **code** and type the chart; it takes effect when you click away. The cards and the
text are the same chart, written two ways.

| You write | You get |
|---|---|
| `C::maj7` | a root and a quality |
| `C:1:maj7` | the first inversion |
| `G::maj/C` | a G chord over a C in the bass |
| `C::maj7*4` | the chord four times in a row |
| `[D::min7, G::7]*2` | a group, played twice |
| `C, G, Am` | bare roots: the chord comes from **Chords › Families**, a minor one for `Am` |

**syntax ↗** opens the full [chord grammar](../reference/token-grammar.md); the
[chord recipes](../reference/chord-recipes.md) list every quality.

### How long it lasts

- **Chords › Chord length** is how long each chord lasts, from **w** (a whole note) to **t**
  (a 32nd). Home's is an eighth: a four-chord chart at **e** changes chord every eighth note.
- The chart repeats until **Time › Length** runs out. **Chords › Play once**
  plays it once through and stops instead.

### Let the engine choose

- **Chords › Families** picks the chord families a bare root draws from: triads, sevenths,
  ninths, quartal and more. With several on, **Family order** takes them at random or in
  turn. A minor root, such as `Am`, draws a family's minor chords: A minor, Am7. Quartal,
  sus, add6 and lyd-dom have none, so for them `Am` plays as `A`.
- **Chords › Shuffle roots** ignores the chart and shuffles a circle of fifths instead,
  different every take.

### Break the chords into a rhythm

**Chords › Chord rhythms** holds rhythms that now and then break up the chords'
even strikes: **+ motif** adds one, written with `c` for the chord and `r` for a rest, as in
`ec, er, sc, qr`. The field suggests a few. **Rhythm rate** sets how often they
come in, from 0 (never) to 1.

## On the command line

`--keys` takes the same chart, and repeats it to fill `--seconds`:

```bash
venv/bin/python music_generator.py \
  --keys "C::maj7, A::min7, D::min7, G::7" \
  --seconds 60 --out my_progression
```

Each chord is `root[:inversion][:quality][/bass]`, and `*N` or `[ … ]*N` repeats:

```bash
# qualities (reference/chord-recipes.md has them all)
--keys "C::maj9, F::13, Bb::min11, Eb::quartal"

# inversions (the Nth chord tone in the bass)
--keys "C::maj7, C:1:maj7, C:2:maj7"

# slash and pedal bass (the bass need not be a chord tone)
--keys "G::maj/C, F::7/Eb, Am::min/E"

# one chord 32 times, or a group four times
--keys "G:1:sus2add6*32"
--keys "[C::maj7, A::min7]*4"
```

`--chord-length {w,h,q,e,s,t}` is **Chord length**; `--chords` with a bare root, and
`--chord-interrupters` with `--chord-fill-rate`, work as they do in the instrument.

### Hold one chord exactly (`--vamp`)

`--vamp` plays exactly the chords you give it, the same stack on every strike, with no
drums and nothing breaking them up:

```bash
# 30 s of straight-eighth Cmaj7 on electric piano, unchanged
venv/bin/python music_generator.py --vamp C::maj7 --chord-length e \
  --bpm 120 --seconds 30 --instrument epiano --out vamp

# a two-chord vamp works too
--vamp "D::min7, G::7"
```

It is shorthand for `--keys … --satb-style static --no-perc` with no chord interrupters.
Anything you set yourself still wins: add `--perc-main …` for a groove, or
`--satb-style block` to let the voicing move. Home is one chord held like this, and
**⌂ Home** brings the instrument back to it.

## See also
[Chord grammar](../reference/token-grammar.md) ·
[Chord recipes](../reference/chord-recipes.md) ·
[The instrument's controls](../reference/instrument-controls.md) ·
[How harmony works](../explanation/how-harmony-works.md) ·
[ADR-0001 (colon tokens)](../explanation/decisions/0001-colon-chord-tokens.md)
