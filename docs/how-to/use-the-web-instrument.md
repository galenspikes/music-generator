---
description: How to make music in the browser, with nothing to install and no theory needed. Turn a knob or change a chord, press play, and hear what changed.
---

# How to use the web instrument

*Goal: make music in the browser — no install, no music theory required. Turn a
knob or edit a chord, press ▶, and hear what you changed.*

Open the hosted instrument: **<https://galenspikes.github.io/music-generator/app/>**
(the landing page at <https://galenspikes.github.io/music-generator/> links to it too).
The music engine runs inside your browser, so there's nothing to install and
nothing is sent to a server. The first visit takes a few seconds to load the
engine and the sounds (about 55 MB, then cached). It opens at home, one chord held, with
its demos under the player: press one to hear what it can do, and press it again to stop.

New to it? The tutorial [Leave home](../tutorials/instrument-1-leave-home.md) takes you
through it step by step.

Presets and songs you save are kept in this browser, on this device. To move
your settings to another device, use **Export** and **Import**.

## The five tabs

Across the top: **Listen · Library · Song · Editor · Docs.**

- **Listen** — the player, a piano-roll of what's playing, and the demos. This is where
  you *hear* the current patch. A demo's **open ›** shows how it's made: a groove on the
  Editor's controls, a song in the Song tab. Change it and **Save** (**Save song** on the Song tab) keeps your own copy.
- **Library** — the demos, then **your saved songs and presets**. Clicking one loads it and
  jumps back to Listen.
- **Song** — the piece as a song: a title, a tempo, defaults (key, mode, instrument,
  voicing, chord length, feel) and a list of sections, each with its own chords, melody and
  groove. **+ Add section** adds one. **▸ Generate & Play** makes a take of the song and
  plays it; **Save song** keeps it in the Library, and a line under the title says whether
  this song is the one playing. With no song loaded, it starts a new one: a
  single section on a starter chart. [Create an arrangement](create-an-arrangement.md) shows how.
- **Editor** — every control, in modules: Chords and Drums on top, then Voices, Bass,
  Drums, Lead, Feel and Time, and the Mix under them. This is where you *shape* the sound.
- **Docs** — the pages for playing the instrument, opening on [Leave home](../tutorials/instrument-1-leave-home.md),
  and the chord recipes to search. **All the docs ↗** opens the rest, the command line included.

## The transport (top bar)

- **Tempo** — beats a minute. Drag right for faster.
- **SoundFont** — the sounds it plays with. It starts with *MuseScore General*. Choose
  **Open a SoundFont…** to play through an `.sf2` or `.sf3` file of your own. The file stays
  on your computer and in this browser, and nothing is uploaded; **×** removes it. If you run
  the instrument yourself, the files in `SoundFonts/` are in the list too.
- **⚄ new take** — keeps all your settings but rerolls the random seed, so you get
  a fresh variation of the same idea. Great for "almost — give me another."
- The little lamp shows status: **generating** (with a live timer) → **ready**.

## Where to start in the Editor

The Editor is a score over a strip. At the top, the two big modules are what plays:
**Chords** and **Drums**. Under them, a row of small modules shapes how it's played:
**Voices**, **Bass**, **Drums** (fills, ghosts, pocket), the **Lead**, off until you switch it
on, which plays a tune over it all, **Feel** and **Time**. Under those, the **Mix** sets each
part's volume, pan, reverb and chorus. The tempo is on the top bar, on every tab.

You don't need to know every control. Each has a **?**: hold the pointer over it, or tap
it on a phone, for what it does. [The instrument's controls](../reference/instrument-controls.md)
lists them all, with what each takes and where it starts. The ones worth reaching for first:

- **Chords › Chart**: the chord progression itself, e.g.
  `C::maj7, A::min9, D::min7, G::13`. This is the heart of the piece.
  [Write chord progressions](write-chord-progressions.md) explains how to write one. Or
  press **build** and put it together as cards: tap a root, a quality, an inversion or a
  bass note, set how many times each repeats, gather chords into a repeating group, and
  press **▸** on a card to hear it. The home page's **Just chords** opens the instrument here.
- **Voices › Voicing**: *satb* is clean four-part harmony. Switch to *dense* and every
  chord tone sounds across the register.
- **Voices › Motion**: *block* voices each chord afresh on every hit. Switch to
  *counterpoint* and the voices move as independent lines; **Line speed** sets how fast
  they move.
- **Drums › Fill rate**: at 0 the groove repeats exactly; turn it up and the
  drums break into fills more often.
- **Bass › Style**: *follow* stays with the harmony; try *walking*, or *none* to
  hear the harmony bare.

Change anything and a new take is ready in a moment; press **▶** to hear it. The fastest
way to learn a control is to move it and listen.

## Save and export your creation

**Save**, in the bar at the top, keeps your settings as a preset in the **Library**. On the
Song tab, where the bar has no Save, **Save song** keeps the song. **⤓ WAV** and **⤓ MIDI**, under the player, give you the audio and the
notes. [Save and export](save-and-export.md) has the rest: the home preset, the Library,
and moving your work to another device.

## From exploring to composing

The instrument opens at home: one held Cmaj7 and nothing else (see
[Stasis and function](../explanation/stasis-and-function.md)). **+ New** starts from a
groove instead, and **⌂ Home** brings every control back home.

1. Change the **Chart** to your own progression.
2. Move one thing at a time away from home: the **voicing**, the **percussion**, the
   **tempo**. Use **⚄ new take** when you're close but not quite there.
3. **Save** it as a preset. **⤓ WAV** gives you exactly what you hear. **⤓ MIDI** gives
   you the notes and the mix to finish in your DAW, which plays them with its own sounds.

## Troubleshooting

- **It's silent.** Press **▶** on the player: nothing plays until you do, and after a
  change the new take waits for **▶** too. If you opened a **SoundFont** of your own,
  does it have the instrument you chose?
- **An error popped up.** The toast tells you what's wrong (e.g. an unrecognized
  chord); click **Details** for the raw message. Fix the flagged field, then press **▶**.
- **A control is greyed out.** It can't change what's playing. Some only apply in
  context: *counterpoint step* only matters when *satb style* is *counterpoint* or
  *arpeggio*, and *bass step* is ignored when *bass style* is *follow*. Hold the pointer
  over it to see what it's waiting for. You can still change it, ready for when it applies.
- **A control is greyed out and won't move.** A song is loaded. It brings its own chords
  and section lengths, so controls like *keys*, *seconds* and *random roots* don't apply
  to it. Press **+ New** to start a groove, where they all do.
- **A control changed only part of a song.** Your change replaces the song's overall
  setting. A section that states its own (its own bass style, say) keeps it. *No perc*
  is the exception: it silences every section.

## See also
[Leave home](../tutorials/instrument-1-leave-home.md) ·
[Write chord progressions](write-chord-progressions.md) ·
[Build percussion patterns](build-percussion-patterns.md) ·
[The instrument's controls](../reference/instrument-controls.md) ·
[Set up for development](set-up-for-development.md)
