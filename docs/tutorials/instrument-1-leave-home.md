---
description: A first lesson in the browser, with nothing to install. Make the five pieces the home page plays, from one held chord to drums, fills and moving voices.
---

# In the instrument 1 — Leave home

*A guided lesson in the [instrument](https://galenspikes.github.io/music-generator/app/),
with nothing to install. You make the five pieces of music the
[home page](https://galenspikes.github.io/music-generator/) plays, one step at a time:
start at home, walk away with chords, give it drums, interrupt them, and let the voices
argue. About fifteen minutes. Follow the steps in order.*

Every step changes a few controls and then plays the result. A change makes a new take,
and **▶** plays it: press **Space**, or **⌘ + Enter** (**Ctrl + Enter** on Windows and
Linux) while you're typing in a field, or **▶** on the **Listen** tab. Press it again to
stop. The first time, the sounds
take a few seconds to load.

## 1. Start at home

Open the [instrument](https://galenspikes.github.io/music-generator/app/). The first visit
takes a few seconds while the engine and the sounds load. It opens at home, with its demos
under the player: each one shows something it can do, and you can come back to them any
time. This lesson starts from home, so leave them be. If you've played one, or changed
anything, press **⌂ Home** first.

![The Listen tab: the player, and the demos under it](pictures/leave-home-1-start.png)

Now set two things, so that what you hear is exactly what the home page plays. Open the
**Editor** tab. Its big modules at the top are the chords and the drums; the row of small
ones under them shapes the sound. In **Time**, in that row:

- Type **7** into **Seed**. The seed decides every choice left to chance, so the same seed
  and the same settings always play the same take. The home page's music was made with 7.
- Set **Length** to **32** seconds, the length of the home page's longest stop: click the
  number under the knob, type it, and press **Enter**.

![The Time module: length 32 seconds, seed 7](pictures/leave-home-2-time.png)

Play it. One chord, C major 7 on an electric piano, in straight eighths at 120 beats a
minute, going nowhere. That's home: every setting starts here, and everything else is
leaving it and coming back. ([Hear it on the home page](https://galenspikes.github.io/music-generator/#home))

## 2. Walk away with chords

In the **Chords** module, type this into **Chart**, then click outside the box (or press
**Tab**) so it takes:

```text
C::maj7, A::min9, D::min7, G::13
```

![The chart with the four chords](pictures/leave-home-3-chords.png)

Then set **Chord length**, just under it, to **w**: each chord rings for a whole note, four beats.

Play it. Four voices move from each chord to the next by the shortest path that still
sounds good. Each chord is a root and a recipe: `A::min9` is A with a minor ninth chord
built on it. **build** shows the same chords as cards you can tap.
([Hear it](https://galenspikes.github.io/music-generator/#chords))

## 3. Give it legs

In the **Drums** module, **Pattern** shows the groove as a step grid. Press **code** to type
it instead, type this, then click outside the box:

```text
eb,eg,ec,eg,ebg,eg,ec,eg
```

Each token is a length and the drums it hits: `eb` is an eighth-note kick (**b**, bass
drum), `eg` a closed hi-hat, `ec` a snare, and `ebg` kick and hi-hat together. Press
**grid** to see it as steps again, and click a step to change it. **? letters** lists every drum.

![The groove on the step grid](pictures/leave-home-4-drums.png)

In the **Bass** module, set **Style** to **octaves**: the bass leaves the chords and
plays a line of its own.

Play it. ([Hear it](https://galenspikes.github.io/music-generator/#drums))

## 4. Now interrupt it

A groove wants to keep going. An interrupter breaks in for a moment, and then the groove
comes back.

In the **Drums** module, press **+ motif** under **Fills** and type the first fill;
press **+ motif** again for the second. Click outside each box when you've typed it.

```text
sc,sc,sc,sc,eb,ec,ebg,eg,qc
eb,ei,ec,sb,sb,ss,ss,st,su,ec,ei
```

Then set **Fill rate**, in the small **Drums** module below, to **0.5**: click the number
under the knob, type it, and press **Enter**. It's how often a fill takes the groove's place: near 0 the groove is
locked and hypnotic, and by 0.5 it never settles.

Play it. ([Hear it](https://galenspikes.github.io/music-generator/#interrupt))

## 5. Let the voices argue

Three changes:

- **Bass › Style**: **walking**.
- **Voices › Motion**: **counterpoint**. Each voice gets a line of its own.
- **Feel › Swing**: **0.45**, typed under the knob as before. The off-beats lean late.

Play it on the **Listen** tab and watch the voices go their own ways. Some hang on too
long into the next chord, some arrive early: suspensions and anticipations.
**Voices › Suspensions** and **Anticipations** set how likely each one is. ([Hear it](https://galenspikes.github.io/music-generator/#voices))

![The player with the take from step 5](pictures/leave-home-5-player.png)

## Coming home

Press **⌂ Home** to bring every control back where it started: one chord, held. Before
you do, **Save** keeps what you made in the **Library**, under a name you choose.

**⚄ New take** makes another take of the same settings with a new seed, a variation you
haven't heard yet; **▶** plays it. Try it on step 4 or 5, where chance has the most say.

## What you learned

- Home is one chord, held. Music is what you do to leave it.
- Chords are written as a root and a recipe, and the voices find their own way between them.
- A groove is short text, or steps on a grid. Interrupters break it up, and the fill rate
  says how often.
- The same seed and settings always play the same take; a new seed is a new variation.

**Next:** [Everything it does](../reference/everything-it-does.md) lists every control, and
[Use the web instrument](../how-to/use-the-web-instrument.md) is a tour of the tabs. To
work from a terminal instead, start [on the command line](command-line-1-first-groove.md).
