# How to shape the voices and bass

*Goal: choose the sounds, and how the four voices and the bass move under the chords. Home
holds one voicing, still, with the bass on the root; everything here is a way to set it
moving. In the instrument first; the [command line](#on-the-command-line) is at the end.*

## In the instrument

The controls are on the **Editor** tab, in the **Voicing**, **Bass** and **Dynamics**
groups. A control that can't change what plays is greyed out; hold the pointer over it to
see what it's waiting for.

![The Voicing group: the instrument, an instrument for each voice, the SATB style, the voicing and the counterpoint knobs](pictures/voicing.png)

### The sound

- **Voicing › instrument** is the sound of the harmony. Type a short name (`epiano`,
  `strings`, `piano`) or a General MIDI number from 0 to 127, or press **browse ▾** for all
  128 General MIDI instruments by family, with a filter. **▶** lets you hear it.
- **Voicing › voice instrument** gives a voice a sound of its own: type one in the
  **Soprano**, **Alto**, **Tenor** or **Bass** box. An empty box uses the main instrument.

### How the voices move

**Voicing › satb style** is the heart of it:

- `static`, home's: the chord is voiced once and held while it stays the same.
- `block`: the chord is voiced afresh on every strike, so the inner voices shift.
- `counterpoint`: each voice moves as its own line.
- `arpeggio`: the voices break the chord into flowing lines, as an arpeggio.

With `counterpoint` or `arpeggio`, **Voicing › counterpoint step** sets how fast the lines
move, in beats per note: lower is busier. With `counterpoint`,
**Voicing › counterpoint suspension prob** is the chance a voice holds its note into the
next chord, and **Voicing › counterpoint anticipation prob** the chance it moves to the next
chord early.

**Voicing › voicing** is `satb`, four voices, or `dense`, which sounds every note of the
chord across the register on the main instrument. Large chords (elevenths, thirteenths,
clusters) ring out whole in `dense`, which has no SATB style.

### The bass

- **Bass › bass style**: `follow`, home's, is the voicing's own lowest voice. `root`,
  `octaves`, `fifths`, `walking` and `arp` are bass lines of their own, built from the
  chords' roots and bass notes; `none` leaves the bass out.
- **Bass › bass step** is how fast that line moves, in beats: 0.5 is eighths, 1 is quarters.
- **Bass › bass lock kick** times the bass line to the kick drum instead, when there are
  drums.

The home page's last stop sets **Voicing › satb style** to `counterpoint` and
**Bass › bass style** to `walking`; [Leave home](../tutorials/instrument-1-leave-home.md)
walks through it.

### Dynamics

- **Dynamics › velocity mode chords** strikes the chords evenly (`uniform`), at random, or
  with a player's small variations (`human`).
- **Dynamics › swing** delays every off-beat: 0 is straight, 0.5 a triplet swing.
- **Dynamics › pan spread** spreads the voices from the centre (0) across the stereo field
  (1).

The voice instruments, the bass lines and pan spread need each voice on its own channel:
**Render › split stems**, which is on unless you turn it off.

## On the command line

Each control here is a flag of the same name: `--instrument`, `--satb-style`, `--bass-style` and
so on ([The instrument's controls](../reference/instrument-controls.md) gives each one).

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
