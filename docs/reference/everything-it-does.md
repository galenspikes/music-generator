---
description: Every part of Capricorn in one list, as the instrument lays it out, with where each is explained.
---

# Everything it does

*Every part of Capricorn, as the [instrument](https://galenspikes.github.io/music-generator/app/)
lays it out, with where each is explained. It runs in your browser: nothing to install, and
nothing you make leaves your device. New to it? Start with the tutorial
[Leave home](../tutorials/instrument-1-leave-home.md).*

## Listen

- **▶** plays a take of what's set, and stops it. **⚄ New take** makes another take of the
  same settings with a new seed: a fresh variation, ready for ▶. The same seed always
  makes the same take.
- The player shows each part (soprano, alto, tenor, bass, drums) and what's playing.
- **⤓ WAV** downloads exactly what you hear. **⤓ MIDI** downloads the notes and the mix,
  which whatever opens it plays with its own sounds.
  ([Save and export](../how-to/save-and-export.md))
- **Demos**, under the player: short pieces that each show one thing it does, from four
  voices in counterpoint to drums that build from nothing, and the song *Leaving Home*.
  One press plays a demo and the next stops it; **open ›** takes it to the rack or the
  Song tab, to see how it's made. **▾ Demos** folds them away, and they stay folded in
  this browser.
- **Tempo**, in the bar at the top, sets the tempo, on every tab.
- **Open a SoundFont…** plays everything with sounds from your computer; it stays until you
  remove it. MuseScore General is the default.

## Library

([Save and export](../how-to/save-and-export.md))

- **Demos**, the same ones as on the Listen tab, first. Change one and **Save** keeps your
  own copy; the demo stays as it was.
- Your saved presets and songs. Click one to open it; it sounds the same whatever was open
  before. Filter them by name, delete them, or make one your home, the preset the instrument
  opens with.
- **Save** keeps the groove or the song you're on, in one step. Saving never replaces
  something without asking, and unsaved work is never dropped without asking.
- **⤓ Export** and **⤒ Import** move your settings between devices as a file.
- Everything saved stays in this browser, shared between its open tabs.

## Song

A piece in sections, played in order. ([Create an arrangement](../how-to/create-an-arrangement.md))

- A title, a tempo, and defaults for every section: key, mode, instrument, voicing, chord
  length, feel (`tight`, `laidback`, `swing` or `funk`) and pedal.
- Each section has its own chords, a melody in scale degrees, a sustain pedal, a groove
  (a drum pattern, fill patterns and how often they break in, and a feel), a lead and a mix. It can repeat,
  change the tempo, and lead into the next with a fill and a crash.
- Move, copy and delete sections; **+ Add section** adds one.
- A song's layers are listed under its sections: each one's name, what plays it and how
  long. They're edited in the song file, and kept through everything done here.
- A song whose form is set going by a rule lists the sections the playing take drew;
  **⚄ new take** draws another. A section with a process says what it changes each pass.
  Both are edited in the song file and kept through everything done here.
- **▸ Generate & Play** makes a take of the whole song; **Save song**, the tab's only Save,
  keeps it in the Library. A line under the title says whether this song is the one playing.

## Editor

Every control, on a score over a strip: **Chords** and **Drums**, what plays, across the
top; **Voices**, **Bass**, the drums' **Drums**, **Lead**, **Feel** and **Time** in a row
under them, and **Mix** in a row of its own. Each has a **?** that says what it does and gives its name in a song file and
its flag; [The instrument's controls](instrument-controls.md) gives each one's range and
where it starts. A control that can't change the take is greyed out and says why; with a
song open, the ones the song decides are locked.

**Chords.** ([Write chord progressions](../how-to/write-chord-progressions.md))

- **Chart**, the chord progression. Type it as text, or press **build** and tap it together
  as cards: a root, a quality, an inversion and a bass note for each chord, how many times
  each repeats, and groups that repeat together. **▸** on a card plays it; the dice
  rerolls a card, a group or every chord once you open its lock.
- **Chord length**, how long each chord rings, from a whole note to a 32nd; **Touch**, how
  evenly the chords are struck (even, random or human).
- **Shuffle roots** shuffles the roots around the circle of fifths instead; **Play once**
  plays the chart once through and stops.
- **Families**, the chord families a bare root draws from (triads, sevenths, ninths,
  extended chords, chromatic mediants, quartal, sus, add6, Lydian dominant), and **Family
  order**, how the next family is chosen.
- **Chord rhythms** and **Rhythm rate**: rhythm motifs that break up the chords,
  and how often. ([Why interrupters](../explanation/stasis-and-function.md))
- **Pedal**, the sustain pedal on the voices: off, held throughout, or lifted at each
  chord and pressed again a 32nd note later.
  ([The pedal](../how-to/configure-instruments-and-voicing.md#the-pedal))

**Drums.** ([Build percussion patterns](../how-to/build-percussion-patterns.md)) The
**Drums switch**, on the module, silences them.

- **Pattern**, the groove, from one of three sources; the lit one plays. **pattern** is
  yours: click hits on a step grid, or press **code** to type it; **? letters** shows which
  drum each letter is. **library groove** picks one from the library instead: rock, blues,
  jazz, funk, salsa, bossa, Afro 12/8, metal and more, each with a tempo range. **stages**
  change the groove as the piece goes.
- **Fills**: patterns that break up the groove, and the fills of library grooves.
  ([Two kinds of chance](../explanation/how-percussion-works.md))
- Under them, **Fill rate**, how often a fill plays, or with its **start** and **end** dials
  a ramp from one rate to another; **Ghosts** and **Ghost drum**, quiet notes in the gaps;
  **Touch** (even, random or human); and **Pocket**, chosen drums laid back behind the
  beat.

**Voices.** ([Shape the voices and bass](../how-to/configure-instruments-and-voicing.md))

- **Sound**: any General MIDI sound, found by name or family, with a preview.
  **S · A · T · B** gives soprano, alto, tenor or bass its own.
- **Motion**: static, block, counterpoint or arpeggio. **Voicing**: four clean voices,
  or dense, every chord tone across the register.
- **Line speed**, **Suspensions** and **Anticipations**: how fast the lines move, and how
  often a voice holds on too long or arrives early. ([How harmony works](../explanation/how-harmony-works.md))

**Bass.** **Style** (follow the harmony, none, root, octaves, fifths, walking, arp);
**Step**, how fast it moves; **Lock to kick**, in time with the kick drum.

**Lead.** A hook over the voices, on its own channel, with a **Lead switch** on the
module's head: a short motif stated, answered and fitted to the chords. **Sound**;
**Motif**, a phrase in scale degrees, or empty for one made from the seed; **Busy**, how busy
a made one is; **Silences**, how often an answer is left out; **Register**, low, mid or
high. ([Shape the voices and bass](../how-to/configure-instruments-and-voicing.md#give-it-a-tune))

**Feel.** Four buttons, `tight`, `laidback`, `swing` and `funk`, each setting swing, the
ghosts, the pocket and the bass lock in one press; the one they match stays lit. **Swing**
delays the off-beats, except a tuplet's notes, which are written where they go.

**Time.** **Length**, how long a take lasts, up to an hour and a half; **Seed**, which take you
hear.

**Mix.** **Channels**, a strip for each voice, the lead and the drums, with its volume, pan,
reverb and chorus from 0 to 127; a knob left alone is grey and shows where the part starts,
and a double-click leaves it alone again. With a song open, it's the song's mix, and each
section can change it in the Song tab. **Width**, the voices across the stereo field;
**Separate tracks** puts each voice on its own track, for its own instrument and place in
the stereo field. ([Shape the voices and bass](../how-to/configure-instruments-and-voicing.md#mix-the-parts))

A number past a control's limit plays at the nearest limit, and a warning says so.

## Docs

The pages for playing the instrument, inside it: it opens on the tutorial, then the
how-to guides, what to look up, and why. The chord recipes open as a list you can search.
A link to any other page opens there too, and **All the docs ↗** opens the docs site.

## Around it

- **[The home page](https://galenspikes.github.io/music-generator/)** tells the idea in
  five stops you can hear: home, chords, drums, interrupters and voices.
- **[The chord reference](https://galenspikes.github.io/music-generator/chords.html)** plays
  every chord recipe, with its notes and set-class analysis.
  ([Chord recipes](chord-recipes.md))
- **Keyboard:** Space plays and stops, and so does ⌘/Ctrl + Enter, even while typing in a
  field; on the Docs tab Space turns the page. ⌘/Ctrl + S downloads the MIDI, **?** lists
  the shortcuts. Tab reaches every knob: the arrows turn it, Page Up and Down move it a
  tenth of the way, Home and End take it to its ends, and Enter opens its number to type.
  The drum grid is one stop for Tab, the arrows move inside it and Space sets or clears a
  step.
- It works on a phone.

## In song files and on the command line

The same engine, from a text file or a terminal, with more to reach for.

- **Song files** add, beyond what the Song tab edits: a lead for every section at once,
  dynamics, any setting changed for one section, settings that move across a section
  (tempo, chord length, loudness, the mix, how often fills and ghost notes come), sections
  written once and played by name, forms set going by a rule (a block repeated a drawn
  number of times, one chosen from several, a shuffled order, a walk from block to block),
  processes that grow, shrink or rotate a melody, the chords or the drums each pass, and
  layers: melodies and drums that run beside the sections, each looping
  at its own length through every section change, their steps set going by the same rules. The instrument plays such songs; Leaving Home is one.
  ([Create an arrangement](../how-to/create-an-arrangement.md),
  [Song format](song-format.md))
- **The command line** makes MIDI and audio files without a browser, plays them, evens out
  their loudness, holds chords exactly as written, and sends a take as it plays to a MIDI
  port, for TouchDesigner or a DAW.
  ([Your first groove, on the command line](../tutorials/command-line-1-first-groove.md),
  [Save and export](../how-to/save-and-export.md#on-the-command-line), [CLI reference](cli-reference.md))
- **The notation** under all of it: chords, drums and melodies as short text, with one
  set of operators for all three: repeats (`*N`), groups, and tuplets, a group fitted to
  a length (`[e1 e2 e3]=q`), which land exactly and which swing leaves alone. A song's
  chord length and steps can be fractions of a beat (`"2/3"`).
  ([Token grammar](token-grammar.md))
