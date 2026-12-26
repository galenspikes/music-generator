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
- **BPM**, in the bar at the top, sets the tempo.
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
  length and feel (`tight`, `laidback`, `swing` or `funk`).
- Each section has its own chords, a melody in scale degrees, and a groove (a drum pattern,
  fill patterns and how often they break in, and a feel). It can repeat, change the tempo,
  and lead into the next with a fill and a crash.
- Move, copy and delete sections; **+ Add section** adds one.
- **▸ Generate & Play** makes a take of the whole song; **Save** keeps it in the Library.

## Editor

Every control, grouped as the instrument shows them. Each has a **?** that says what it does;
[The instrument's controls](instrument-controls.md) gives each one's range, where it starts and its flag.
With a song open, the controls that don't apply to songs are greyed out.

**Engine.** **bpm** (tempo); **chord len**, how long each chord rings, from a whole note to a
32nd; **seconds**, how long a take lasts, up to ten minutes; **seed**, which take you hear.

**Harmony.** ([Write chord progressions](../how-to/write-chord-progressions.md))

- **keys**, the chord progression. Type it as text, or press **build** and tap it together
  as cards: a root, a quality, an inversion and a bass note for each chord, how many times
  each repeats, and groups that repeat together. **▸** on a card plays it; the dice
  rerolls a card, a group or every chord once you open its lock.
- **random roots** shuffles the roots around the circle of fifths instead; **full
  progression** plays the keys once through and stops.
- **chords**, the chord families a bare root draws from (triads, sevenths, ninths,
  extended chords, chromatic mediants, quartal, sus, add6, Lydian dominant), and **chords
  order**, how the next family is chosen.
- **chord interrupters** and **chord fill rate**: rhythm motifs that break up the chords,
  and how often. ([Why interrupters](../explanation/stasis-and-function.md))

**Voicing.** ([Shape the voices and bass](../how-to/configure-instruments-and-voicing.md))

- **instrument**: any General MIDI sound, found by name or family, with a preview.
  **voice instrument** gives soprano, alto, tenor or bass its own.
- **satb style**: static, block, counterpoint or arpeggio. **voicing**: four clean voices,
  or dense, every chord tone across the register.
- **counterpoint step**, **counterpoint suspension prob** and **counterpoint anticipation
  prob**: how fast the lines move, and how often a voice holds on too long or arrives
  early. ([How harmony works](../explanation/how-harmony-works.md))

**Bass.** **bass style** (follow the harmony, none, root, octaves, fifths, walking, arp);
**bass step**, how fast it moves; **bass lock kick**, in time with the kick drum.

**Percussion.** ([Build percussion patterns](../how-to/build-percussion-patterns.md))

- **perc main**, the groove. Type it, or press **grid** and click hits on a step grid; **?
  letters** shows which drum each letter is. **no perc** silences the drums.
- **perc main key** picks a groove from the library instead: rock, blues, jazz, funk,
  salsa, bossa, Afro 12/8, metal and more, each with a tempo range. **perc intr keys** adds
  library grooves' fills.
- **perc interrupters** and **perc fill rate**: fills that break up the groove, and how
  often. ([Two kinds of chance](../explanation/how-percussion-works.md))
- **perc stages** changes the groove as the piece goes, and **perc fill curve** ramps the
  fill rate across them.
- **perc ghost rate** and **perc ghost note**: quiet notes in the gaps. **perc pocket**
  lays chosen drums back behind the beat.

**Dynamics.** **velocity mode chords** and **velocity mode drums** (even, random or human);
**feel**, which sets swing, the ghost rate, the pocket and the bass lock in one press;
**swing**; **pan spread**, the voices across the stereo field.

**Render.** **split stems** puts each voice on its own track, for its own instrument and
place in the stereo field.

A number past a control's limit plays at the nearest limit, and a warning says so.

## Docs

These pages, inside the instrument. The chord recipes open as a list you can search.

## Around it

- **[The home page](https://galenspikes.github.io/music-generator/)** tells the idea in
  five stops you can hear: home, chords, drums, interrupters and voices.
- **[The chord reference](https://galenspikes.github.io/music-generator/chords.html)** plays
  every chord recipe, with its notes and set-class analysis.
  ([Chord recipes](chord-recipes.md))
- **Keyboard:** ⌘/Ctrl + Enter plays and stops, ⌘/Ctrl + S downloads the MIDI, **?** lists
  the shortcuts.
- It works on a phone.

## In song files and on the command line

The same engine, from a text file or a terminal, with more to reach for.

- **Song files** add, beyond what the Song tab edits: a generated lead line, the mix of
  each voice, dynamics, any setting changed for one section, and sections written once and
  played by name. The instrument plays such songs; Leaving Home is one.
  ([Create an arrangement](../how-to/create-an-arrangement.md),
  [Song format](song-format.md))
- **The command line** makes MIDI and audio files without a browser, plays them, evens out
  their loudness, and holds chords exactly as written.
  ([Your first groove, on the command line](../tutorials/command-line-1-first-groove.md),
  [Save and export](../how-to/save-and-export.md#on-the-command-line), [CLI reference](cli-reference.md))
- **The notation** under all of it: chords, drums and melodies as short text.
  ([Token grammar](token-grammar.md))
