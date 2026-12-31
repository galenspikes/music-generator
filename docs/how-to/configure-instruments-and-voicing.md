---
description: How to choose the sounds, how the four voices and the bass move under the chords, and a tune over them.
---

# How to shape the voices and bass

*Goal: choose the sounds, how the four voices and the bass move under the chords, and a
tune over them. Home holds one voicing, still, with the bass on the root; everything here
is a way to set it moving. In the instrument first; the [command line](#on-the-command-line) is at the end.*

## In the instrument

The controls are on the **Editor** tab, in the **Voices**, **Bass**, **Feel** and **Mix**
modules along the bottom and the **Lead** under them, with each chord's touch and the
pedal in **Chords**. A control that can't change what plays is greyed out; hold the pointer over it to
see what it's waiting for.

![The Voices module: the sound, a sound for each voice, the motion, the voicing, and the line speed, suspensions and anticipations](pictures/voicing.png)

### The sound

- **Voices › Sound** is the sound of the harmony. Type a short name (`epiano`,
  `strings`, `piano`) or a General MIDI number from 0 to 127, or press **browse ▾** for all
  128 General MIDI instruments by family, with a filter. **▶** lets you hear it.
- **Voices › S · A · T · B** gives a voice a sound of its own: type one in the
  **Soprano**, **Alto**, **Tenor** or **Bass** box. An empty box plays the **Sound**, and shows it in grey.
  With a song open, the boxes hold the song's own voices, for every section; a section
  that gives a voice its own sound in the song file still plays it.

### How the voices move

**Voices › Motion** is the heart of it:

- `static`, home's: the chord is voiced once and held while it stays the same.
- `block`: the chord is voiced afresh on every strike, so the inner voices shift.
- `counterpoint`: each voice moves as its own line.
- `arpeggio`: the voices take turns, one figure from bass to soprano, each on the note
  the chord gave it (so the inner two can cross), starting again on every chord (short
  chords carry it on). With a bass style,
  the bass leaves the figure to the other three.

With `counterpoint` or `arpeggio`, **Voices › Line speed** sets how fast the lines
move, in beats per note: lower is busier. With `counterpoint`, **Voices › Suspensions** is
the chance a voice holds its note into the next chord, and **Voices › Anticipations** the
chance it moves to the next chord early.

**Voices › Voicing** is `satb`, four voices, or `dense`, which sounds every note of the
chord across the register on the **Sound**, stacked as its recipe is written: fourths
as fourths, a thirteenth spread upward. Large chords (elevenths, thirteenths,
clusters) ring out whole in `dense`, which has no motion of its own.

### The pedal

**Chords › Pedal** is the sustain pedal, on the voices and a tune, not the lead or the
drums. It is what a piano's harmony wants: sounds that overlap, hang and die away.

- `off`, home's: each note stops when it ends, so a chord before a rest goes dry.
- `held`: down for the whole take, or, in a song, for the whole section, and on across
  the next section if that is held too. Everything struck rings on together, a wash.
- `change`: lifted as each chord sounds and pressed again a 32nd note later, as a
  pianist pedals a progression: each chord rings into the next without blurring with it.

Held to the very end, the pedal comes up two seconds after the last note, so the last
chord dies away rather than stopping. In the **Song** tab each section has its own
**pedal**, under its melody; the song's default is in the row at the top.

### The bass

- **Bass › Style**: `follow`, home's, is the voicing's own lowest voice. `root`,
  `octaves`, `fifths`, `walking` and `arp` are bass lines of their own, built from the
  chords' roots and bass notes; `none` leaves the bass out.
- **Bass › Step** is how fast that line moves, in beats: 0.5 is eighths, 1 is quarters.
  A chord struck again straight after itself doesn't start the line over: it carries on
  as over one chord held, for as long as the chord lasts. On home's Cmaj7 in eighths, `octaves` leaps
  between two Cs and `arp` climbs C, E, G, B. Different chords shorter than a step each
  play their root. When the chords rest (an `r` in a chord rhythm), a bass line of its
  own plays on through the rest, on the chord before it; `follow` rests with them.
- **Bass › Lock to kick** times the bass line to the kick drum instead, when there are
  drums.

The home page's last stop sets **Voices › Motion** to `counterpoint` and
**Bass › Style** to `walking`; [Leave home](../tutorials/instrument-1-leave-home.md)
walks through it.

### Give it a tune

The **Lead** module plays a hook over the voices, on a sound and a channel of its own: a
short motif, stated, then answered, moved to fit each chord and varied as the piece goes
on. Its switch, on the module's head, turns it on; at home it's off.

- **Lead › Sound** is chosen as the voices' is: a short name, a number, or **browse ▾**.
- **Lead › Motif** is a phrase in scale degrees, like `q1 e2 e3 h5`, the same as a song's
  melody ([the grammar](../reference/token-grammar.md)). It comes round as often as it is
  long: a motif of three beats every three beats. Left empty, one of four beats is made
  from the seed, so **⚄ new take** gives a new motif.
- **Lead › Busy** is how busy a made motif is, from sparse (0) to busy (1). A written one
  keeps its own rhythm, so Busy is greyed out.
- **Lead › Silences** is how often an answer is left out, so the motif has room to
  breathe: 0 never, 1 always.
- **Lead › Register** puts it low, in the middle, or high, over the voices.

The key comes from the chords. Each phrase's first note, and the first note over each new
chord, move to the nearest note of the chord sounding under them, so the tune meets the
harmony where it changes; the notes between keep the motif's steps. With a song open the Lead is locked: each
section's **lead** in the Song tab sets its own
([Create an arrangement](create-an-arrangement.md#the-sections)).

### Touch, swing and width

- **Chords › Touch** strikes the chords evenly (`uniform`), at random, or with a player's
  small variations (`human`): a little more on each beat, and no beat stronger than another,
  so it never implies a meter the chords don't.
- **Feel › Swing** delays every off-beat: 0 is straight, 0.5 a triplet swing.
- **Mix › Width** spreads the voices from the centre (0) across the stereo field (1).

The voice sounds, the bass lines, the lead, the width and the voices' mix need each voice
on its own channel: **Mix › Separate tracks**, which is on unless you turn it off.

### Mix the parts

**Mix › Channels** has a strip for each voice, the lead and the drums, with four knobs from
0 to 127: **vol**, how loud; **pan**, from the left (0) through the centre (64, shown as
**C**) to the right (127); **reverb**, how much room; and **chorus**, how much shimmer. A
knob left alone is grey and shows where the part starts: volume 96 (the drums 118), the pan
**Width** gives it, no reverb or chorus. Turn it and it's set; double-click it, or press a
strip's **×**, and it's left alone again. A strip whose part isn't playing is greyed out
and says why.

With a song open, the mixer is the song's own mix, for every section; a section can change
it in the Song tab ([Create an arrangement](create-an-arrangement.md#the-sections)).

## On the command line

Each control here has a flag: the sound is `--instrument`, the motion `--satb-style`, the bass
style `--bass-style`, and so on ([The instrument's controls](../reference/instrument-controls.md) gives each one).

```bash
--instrument strings
--instrument 73        # any General MIDI program (0-127); 73 is flute

# a voice's own instrument; voices: soprano, alto, tenor, bass
--instrument epiano --voice-instrument bass=33
--instrument strings --voice-instrument bass=bass --voice-instrument soprano=saw

# bass lines
--bass-style octaves --bass-step 0.5   # root and octave, in eighths
--bass-style walking --bass-step 1.0   # a walking line in quarters

# how the voices move
--satb-style block
--satb-style counterpoint --counterpoint-step 0.25
--satb-style arpeggio --counterpoint-step 0.125

--velocity-mode-chords human

# the sustain pedal: held throughout, or lifted at each chord
--instrument piano --pedal held
--instrument piano --pedal change

# a lead over the voices
--lead --lead-instrument flute --lead-register mid
--lead --lead-motif 'q1 e2 e3 h5' --lead-rests 0.5

# the mix: a part's vol, pan, reverb or chorus, from 0 to 127
--mix drums.vol=66 --mix soprano.pan=90 --mix soprano.reverb=70
```

`--voicing dense` with large chords lets every note sound:

```bash
venv/bin/python music_generator.py \
  --keys 'C::maj9, A::min11, F::maj7#11, G::13, E::mystic, Db::messiaen_resonance' \
  --voicing dense --instrument strings --chord-length w --out colors
```

## See also
[Write chord progressions](write-chord-progressions.md) ·
[The instrument's controls](../reference/instrument-controls.md) ·
[How harmony works](../explanation/how-harmony-works.md)
