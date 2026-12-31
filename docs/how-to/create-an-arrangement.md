---
description: How to make a piece in sections played in order, each with its own chords, melody and groove, in the Song tab or in a song file.
---

# How to create an arrangement

*Goal: a piece in sections played in order, each with its own chords, melody and groove,
so it can leave home and come back. In the instrument's **Song** tab first; a
[song file](#in-a-song-file) can do more, and that comes after.*

## In the Song tab

![The Song tab: a song called Away and back, in three sections, home, away and home again](pictures/song-tab.png)

### Start a song

Press **Song**. With no song open it starts a new one: **Untitled song**, at 120, with one
section, **A**, playing the chords `C::maj7, A::min9, D::min7, G::13` twice. To take a
finished song apart instead, open **Leaving Home** from **Library › Songs**.

### The song

Across the top are the song's title and its tempo (**♩=**), and a line that says whether
this song is the one playing: *not playing yet*, *changed since it last played*, or
*playing*. Below them, **Defaults** apply
to every section:

- **key** and **mode**, which a melody's scale degrees are counted in. Left empty, they come
  from the chords.
- **instrument**, the sound, as in **Voices › Sound** on the Editor.
- **voicing**, how the voices move: `block`, `static`, `counterpoint` or `arpeggio`, as in
  **Voices › Motion**.
- **chord len**, how long each chord lasts, as in **Chords › Chord length**.
- **feel**, where the groove sits: `tight`, `laidback`, `swing` or `funk`. Each is a set of
  values for **Feel › Swing**, the ghosts and pocket under **Drums**, and
  whether the bass locks to the kick ([Feel presets](#feel-presets)). Left empty, the song
  has none.

An empty box plays what it shows in grey.

### The sections

Each section has a name, **×** for how many times its chords play, **beats** for a length
in beats instead (while it's set, × is greyed out: beats wins), and **♩** for a tempo of its
own (empty: the song's). **↑ ↓** move it, **⧉** copies it just below, and **✕** deletes it
(a song keeps at least one). **+ Add section** adds one at the end.

- **chords** are written as in **Chords › Chart**
  ([Write chord progressions](write-chord-progressions.md)).
- **melody** is a tune in scale degrees: `q1 e2 e3 h5` is a quarter on the first degree,
  two eighths on the second and third, and a half on the fifth. It takes the place of the
  top voice for that section, and repeats to fill it. Left empty, the section has no melody,
  unless the song file gives every section one: then the box shows it in grey. The
  [melody grammar](../reference/token-grammar.md) has accidentals, octaves and rests.
- **groove** opens the section's drums: a **feel** of its own (left empty, the song's,
  which the box shows in grey); the **perc pattern**, written as in
  **Drums › Pattern** ([Build percussion patterns](build-percussion-patterns.md));
  **fill patterns**, edited as in **Drums › Fills**, with **+ motif**; and
  the **fill rate**, from 0 to 1, how often one of them plays in the main pattern's place.
- At the bottom of the groove, two ways to lead into the next section: **fill at the end**,
  the section's last beats (`4`, or `2` for the last two) given to one of its fill
  patterns, and **crash on the next section**, a crash cymbal on its first beat. The last
  section's crash is greyed out: nothing comes after it.

Without fill patterns, the fill rate and the fill at the end have nothing to play, so
they're greyed out.

- **lead** opens the section's lead, a hook over the voices, and says beside it which
  sound plays it, or *off*. **plays a lead** turns it on; then its **sound**, its
  **motif** in scale degrees (left empty, one is made from the seed), **busy**, how busy a
  made motif is, **silences**, how often an answer is left out, and its **register**, low,
  mid or high. An empty box plays the engine's default, shown in grey, or the song file's,
  if it gives every section a lead. Leaving Home's far points race on a violin
  ([Shape the voices and bass](configure-instruments-and-voicing.md#give-it-a-tune) says
  more).
- **mix** opens the section's mix: the volume, pan, reverb and chorus of each voice, the
  lead and the drums, from 0 to 127, and says beside it how many the section sets. A
  section changes only what it sets; an empty box shows in grey what plays there, which is
  what the song's mix (**Editor › Mix**) or an earlier section left it at. Leaving Home
  puts its drums under the strings this way.

A few boxes take a number or two: **♩**, **fill rate**, **busy**, **silences** and every
mix box. Write `80:110` in **♩** and the section speeds up from 80 to 110 across its length;
write `20:110` in a volume box and that part swells under whatever it holds. See
[Settings that move](#settings-that-move-paths).

### Hear it and keep it

**▸ Generate & Play** makes a take of the whole song and plays it, on the **Listen** tab.
**Save song** keeps the song in **Library › My Songs** under its title, and asks before
replacing a song with the same title; then it plays the version saved.

The **Editor** shapes the whole song's sound: a control changed there replaces the song's
own setting, except in a section that sets its own (the **Drums** switch silences every
section). **Chart**, **Shuffle roots**, **Play once**, **Length** and **Separate tracks** are
greyed out while a song is open, because the song decides them.

### A song that leaves home and comes back

From home, press **Song**, and:

1. Type **Away and back** as the title, and rename section A **home**.
2. Press **⧉** on **home**. Rename the copy **away**, give it the chords
   `E::min7, A::7, D::min7, G::7`, and under **groove** the perc pattern
   `eb,eg,ec,eg,ebg,eg,ec,eg`.
3. Press **⧉** on **home** again, and **↓** on the new copy to move it to the end. Rename it
   **home again**, set its **×** to 1, and give it the melody `h3 h2 w1`.
4. Press **▸ Generate & Play**, then come back to **Song** and press **Save song**.

This is the song file it saves:

```yaml
title: Away and back
tempo: 120
defaults:
  key: C
  mode: major
  instrument: epiano
  satb: arpeggio
  chord_length: h
sections:
- name: home
  repeat: 2
  keys: C::maj7, A::min9, D::min7, G::13
- name: away
  repeat: 2
  keys: E::min7, A::7, D::min7, G::7
  perc:
    main: eb,eg,ec,eg,ebg,eg,ec,eg
- name: home again
  repeat: 1
  keys: C::maj7, A::min9, D::min7, G::13
  melody: h3 h2 w1
```

### What only a song file can do

A song file can say more than the Song tab shows: a lead for every section at once, a
loudness arc, a target length, each section's own bass and voices, more
[settings that move](#settings-that-move-paths), and
[layers](#layers-parts-with-their-own-lengths). The Song tab keeps all of it when you edit a
song that has it, and lists the layers.
A song written with [`blocks` and `form`](#write-each-section-once-blocks-form) opens there
as the sections it plays, and is saved that way, as the tab says. A form
[set going by a rule](#a-form-set-going-by-a-rule) opens as it is: the tab lists the
sections the playing take drew, and the rule is edited in the file. A section with a
[process](#material-that-changes-each-pass-process) says so, and keeps it through edits.

To bring a song file into the instrument, open it with **⤒ Import**. It's read as the command
line reads it, so a mistake in it gets the same message, and nothing changes until it reads.
It plays the same as with `--song`, and it's kept once you press **Save song**. A
`soundfont:` in the file is for the command line: the instrument plays the SoundFont chosen
in its top bar, and the Song tab says so.

To take a song back out, press **⤓ .yml** on the Song tab. It writes the song as it plays:
whatever you changed on the Editor's controls is written into its `defaults` (a section's
own setting still wins, and a new tempo scales each section's own), and a form is written
out as its sections, unless it's set going by a rule, which stays a rule. A song file can't
hold the seed, the touch or the drums switch, so the first lines say how to play this same
take (with a rule, the seed draws the same form again):

```text
# This take: venv/bin/python music_generator.py --song night-drive.yml --seed 417 --velocity-mode-chords uniform --velocity-mode-drums uniform
```

Changes in the Song tab that haven't played yet aren't in it: press **▸ Generate & Play**
first. Comments in a file you imported aren't kept.

## In a song file

### Render a song

```bash
venv/bin/python music_generator.py --song songs/my_song.yml --out my_song
```

For a finished one to take apart, open `songs/leaving-home.yml`, or **Leaving Home** in the
web instrument's library. Adding `--seed 42` plays the same take the instrument opens with.

Add `--stems` to also write each part that plays (soprano/alto/tenor/bass, the
drums, the lead) as its own standalone MIDI file alongside the main one —
`my_song_soprano.mid`, `my_song_bass.mid`, ... — directly importable into a DAW
for external mixing/mastering. A part that plays nothing gets no file. Works for both the song path and the flat `--keys` path;
needs split stems (the default — `--no-split-stems` disables it).

### The song file

A *song* is global settings + `defaults` + an ordered list of `sections`. Each
section overrides the defaults and supplies its own `keys`:

```yaml
title: My Song
tempo: 116

defaults:                      # applied to every section unless overridden
  instrument: epiano
  voices: { bass: 32 }         # per-voice GM program
  bass: { style: walking, step: 0.5 }
  satb: arpeggio
  chord_length: h
  perc:
    main: "er,eg,er,eg, er,eg,er,ei"
    interrupters: ["er,eg,er,eg, sc,sc,sc,sc, ec,ei"]   # a fill
    fill_rate: 0.08            # how often it takes the groove's place

sections:
  - name: head
    repeat: 2                  # play this section twice
    keys: "A::min7, D::7, G::maj7, C::maj7"

  - name: solo
    repeat: 2
    instrument: saw            # override just for this section
    perc: { fill_rate: 0.18 }  # busier fills in the solo
    keys: "A::min7, D::7, G::maj7, C::maj7"

  - name: outro
    satb: block
    perc: { fill_rate: 0.02 }  # settle down
    keys: "A::min7, D::7, G::min, G::min"
```

A misspelled setting or value, or a typo in a section's chords, melody or drums, is an
error that says where it is and suggests the nearest real name or how to write it; an out-of-range number plays at the nearest limit, with a
warning. A command-line setting the song decides for itself (`--keys`, `--seconds`)
is left out, with a warning. The [song format](../reference/song-format.md) lists every
setting and what it accepts.

### Add a melody

A section can carry a real tune on top of the harmony. Set `melody` to a line in
the [scale-degree grammar](../reference/token-grammar.md) (`q1 e2 e3 q5 …`); it
plays on the **soprano** channel and replaces the SATB soprano for that section,
so the top line is the melody; an arpeggio runs on through the other three voices. Give it its own patch with
`voices: { soprano: … }`.

```yaml
defaults:
  key: C            # tonic for the melody (else inferred from the chords)
  mode: major       # major | minor | dorian | …
  voices: { soprano: sax }   # the lead patch

sections:
  - name: head
    melody: "q5 q6 q7 h1' q7 q6 h5"   # scale degrees; b3/#4 for accidentals
    keys: "A::min7, D::7, G::maj7, C::maj7"
```

The melody tiles to fill the section, so write one phrase and let `repeat` loop it.
Use `melody_relative: chord` to have a short motif re-fit each chord (degree 1
lands on the current chord's root) — nice for solos over changes. Sections without
a `melody` keep their SATB top voice as before.
See [ADR-0005 (scale degrees)](../explanation/decisions/0005-scale-degree-melody.md)
for why the grammar uses degrees, and
[token grammar §4](../reference/token-grammar.md) for the full syntax
(accidentals, octave marks, rests).

### Add a lead (the hook)

Where `melody` plays a literal tune on the soprano channel, `lead` is a
*generator*: it states a short motif and develops it across the section —
restated and transposed to fit each chord, answered with inversions and
sequences, with call-and-response silence between phrases. A phrase is as
long as the motif: one of three beats comes round every three beats. The lead gets its
own 5th channel (and its own stem with `--stems`), and the full SATB keeps
playing underneath it:

```yaml
sections:
  - name: chorus
    keys: "F::maj7, G::7, E::min7, A::min7"
    lead:
      instrument: sax          # any GM name/alias/number (default: sax)
      motif: "q1 e2 e3 q5 hr"  # scale-degree grammar; omit to auto-generate
      density: 0.5             # 0-1, only used when generating: busier motif
      rests: 0.3               # 0-1: chance a response phrase stays silent
      register: high           # low | mid | high
```

- **Pitch rule (hybrid):** degrees resolve against the section `key`/`mode`
  (inferred from the chords when unset); a phrase's first note, and the first
  note over each new chord, snap to the nearest tone of the chord sounding
  under them, so the line meets the harmony where it changes. The final note
  cadences on a chord tone.
- **Motif:** give one in the [scale-degree grammar](../reference/token-grammar.md)
  and it is developed verbatim-first; omit it and one of four beats is
  generated (seed-reproducible via `--seed`).
- Per-section like everything else — put `lead` only on the chorus/solo, and
  target it in `mix` (`mix: { lead: {reverb: 60, vol: 110} }`) like any voice.

### Write each section once: `blocks` + `form`

Instead of writing out every repeat of a verse/chorus by hand, define each
section once under `blocks` and sequence them by name under `form`:

```yaml
blocks:
  verse:  { keys: "A::min7, D::7, G::maj7, C::maj7", beats: 16,
            bass: { style: root } }
  chorus: { keys: "F::maj7, G::7, E::min7, A::min7", beats: 16,
            bass: { style: octaves }, voices: { soprano: saw } }

form: [verse, chorus, verse, chorus]
```

Each occurrence gets a default name from its block (`verse`, then `verse-2` on
repeat) so tempo/program events stay easy to trace. Give one occurrence its own
tweak — a louder second chorus, say — with a `{block_name: overrides}` entry
instead of a bare name:

```yaml
form: [verse, chorus, verse, {chorus: {tempo: 130, perc: {fill_rate: 0.2}}}]
```

`form` + `blocks` replaces `sections` entirely when present; use whichever
reads better for a given song (a linear chart is often clearer as plain
`sections`, a repeating song form is clearer as `blocks` + `form`).

The instrument's Song tab edits sections only: a song written this way opens there
written out as the sections it plays (`verse`, `chorus`, `verse-2`, …, each with its own
changes), and **Save song** keeps it as those sections. The file it came from doesn't
change.

### A form set going by a rule

A form can also be a rule that each take plays out its own way: how many times a block
repeats, which of several comes next, what order they come in, or a walk from one to
another. Riley's *In C* lets each player choose how long to stay on a cell; an open form
deals its fragments in a new order every time.

```yaml
blocks:
  drone: { keys: "A::sus2", beats: 8 }
  rise:  { keys: "F::maj7/A, G::sus2/A", beats: 8 }
  far:   { keys: "D::min9/A", beats: 8 }
  near:  { keys: "E::sus4/A", beats: 8 }

form:
  - { drone: { times: "2:4" } }        # two to four times, drawn each take
  - { shuffle: [rise, far, near] }     # each once, in a drawn order
  - { choose: { drone: 3, far: 1 } }   # drone three times as often as far
```

A walk moves from block to block, each move drawn from where it is, for a number of
`steps` or `until` a time has passed; with `length`, a song that loops draws its form
again each pass, so a long piece never quite repeats:

```yaml
length: { seconds: 180 }
form:
  - walk:
      from: drone
      moves: { drone: [rise, far], rise: [drone, near], far: [drone], near: [drone, rise] }
      until: { seconds: 60 }
```

The same seed draws the same form, and **⚄ new take** draws another. Every entry is in the
[song format](../reference/song-format.md#form).

### Material that changes each pass: `process`

A process changes one part of a section each time it comes round. `add` grows a figure a
note at a time, as Philip Glass does; `subtract` takes notes away; `rotate` starts the
figure one note later each pass, so it slides against everything that stays put, as in
Steve Reich's phasing pieces. It acts `on` the `melody`, the chords (`keys`) or the
drums' `main` pattern:

```yaml
sections:
  - name: grows
    keys: "A::min*4, F::maj/A*4, D::min/A*4, E::sus4/A*4"
    melody: "e1 e2 e3 e4 e5 e6 e7 e1'"
    process: { on: melody, kind: add, from: 2, back: true, beats: 8 }
  - name: shifts
    keys: "C::maj7"
    perc: { main: "sb,sr,sq,sr,sb,sb,sq,sr,sq,sr,sb,sr" }
    melody: "s1 s2 s5 s1 s2 s5 s2 s1 s5 s2 s1 s3"
    process: { on: melody, kind: rotate, times: 4 }
```

`grows` plays the first two notes for eight beats, then three, and so on up to all eight
and back down. `shifts` plays its tune four times round, then again a sixteenth later,
over drums that don't move, until the tune is back where it began. A section with a
process and no `beats` lasts one run of it; with `beats`, `rotate` carries on round and
the others hold their last figure. See [`process`](../reference/song-format.md#process).

### Transitions between sections

By default sections hard-cut into each other. A section can opt into a
`transition` to smooth the boundary:

```yaml
sections:
  - name: verse
    keys: "Am, F, C, G"
    perc: { main: "qb,eg,qc,eg", interrupters: ["sc,sc,sc,sc"] }
    transition: { fill: 4, crash: true }
```

- `fill` replaces the last N beats of the section's drum timeline with one of the
  section's `perc.interrupters`, played back to back. Without any there is no
  fill to play (the main pattern just carries on), and the generator says so. It
  accepts a number of beats (`4`, `1.5`) or a string like `"4beats"`.
- `crash` adds a crash-cymbal hit on the *next* section's downbeat (skipped on
  the last section, since there's nothing after it to accent).

Voice leading also carries across the cut automatically: the soprano line and
bass register continue from the end of one section into the start of the
next, instead of every section re-centering its voicing from scratch.

### Dynamics arc

Give a section a `dynamics.intensity` to shape the piece's loudness/density
over time — a quiet verse building into a loud chorus, say:

```yaml
sections:
  - name: verse
    keys: "Am, F, C, G"
    dynamics: { intensity: 0.6 }
  - name: chorus
    keys: "F, G, C, Am"
    dynamics: { intensity: 1.1 }
```

`intensity` defaults to `1.0` (the engine's plain defaults: chord/voice
velocity base 78, percussion density as configured by `perc.fill_rate`).
Below 1.0 softens both; above 1.0 pushes both harder. It scales:
- **velocity** — chord, voice, and drum note-on velocities, at render time
  (multiplies the base before the human/random velocity humanization runs).
- **percussion density** — the section's `perc.fill_rate` (probability of a
  fill motif vs. the main pattern), scaled down for a sparser feel or up for
  a busier one. It needs fill patterns (`perc.interrupters`) to play.

### Settings that move: paths

A section's setting written as two values in quotes, `"start:end"`, moves in a straight
line from the first to the second across the section: a path. A change that takes a
minute, not a section boundary:

```yaml
sections:
  - name: lengthening
    keys: "C::maj7, D::min7/C"
    beats: 96
    instrument: organ
    satb: block
    chord_length: "e:4"                 # struck every eighth at first, every four beats by the end
    perc: { main: "se,se,se,se" }
    mix: { soprano: { reverb: "10:90" }, drums: { vol: "100:40" } }
  - name: settling
    keys: "C::maj7"
    beats: 32
    tempo: "120:96"                     # slows as it goes
    dynamics: { intensity: "1.0:0.5" }
```

What can move, and how often each is read, is in the
[song format](../reference/song-format.md#paths): the tempo, swing, chord length and
rhythm rate, the loudness, every mix send, the drums' fill and ghost rates, the lead's
busyness and silences, and the speed and odds of the moving voices and the bass. A send
on a path moves under a held note; the others take their new value at the next note,
chord or pass of the groove. A path belongs to its section: `defaults` hold one value.

### Targeting a length

Rather than sizing each section's `beats`/`repeat` by hand, give the song a
target duration and let it loop the whole form to fit:

```yaml
title: Long Groove
tempo: 120
length: { seconds: 1200 }   # ~20 minutes

sections:
  - name: verse
    keys: "Am, F, C, G"
  - name: chorus
    keys: "F, G, C, Am"
```

The full section sequence repeats (`verse`, `chorus`, `verse-loop2`,
`chorus-loop2`, ...) until the arrangement's real-world duration — computed
per section from its own tempo, since per-section tempo means beats-to-seconds
isn't constant across the song — reaches the target. The final repeat is
trimmed (its length re-expressed in `beats`) to land exactly on target rather
than overshooting by a whole extra pass. Combine with `form`/`blocks` to keep
a repeating song structure readable at any length.

A target shorter than the song stops it there, partway through if need be. The
target can be up to 5400 seconds, an hour and a half, the longest any song or groove
plays.

### Layers: parts with their own lengths

At a section change every part starts again from the top of what it plays. A layer
doesn't: it runs beside the sections from the song's start, through every change, and loops
what it plays at its own length. Below, a 7-beat tune and a 9-beat one start together again
only every 63 beats, and a drum layer keeps going while the chords move on.

```yaml
title: Three Loops
tempo: 84
sections:
  - name: low
    keys: "D::min9"
    chord_length: w
    beats: 48
  - name: lifted
    keys: "Bb::maj7#11"
    chord_length: w
    beats: 48
layers:
  - name: glass
    instrument: celesta
    steps:
      - beats: 96
        melody: "q5 e3 er q1' h.6 qr"           # 7 beats
  - name: reed
    instrument: clarinet
    mix: { pan: 30, reverb: 60 }
    steps:
      - beats: 5                                 # comes in late
      - beats: 91
        melody: "h3 q2 er e1 w5 qr"            # 9 beats
  - name: sticks
    steps:
      - beats: 96
        perc: { main: "ee, er, ey, er, ey, er, ee, ey, er, ee, ey" }   # 5.5 beats
```

A layer is a list of `steps`, one after another. A step plays a `melody` or drums (`perc`)
for its `beats`, or nothing, for a silence. A melody takes the key of the section sounding
under each note, so `glass` and `reed` move to B♭ with the chords; give the layer or a step
a `key` to keep it where it is. Each melodic layer has a channel and a `mix` of its own; drum
layers play on the drum channel. Every layer draws from its own random source, so adding one
changes nothing else the song plays. A layer stops where the song ends, and a song can be
only layers, as long as its longest. See [Layers](../reference/song-format.md#layers).

A layer's steps can be set going by a rule, as a [form](#a-form-set-going-by-a-rule) can.
Name its steps as `cells` and play them by name, each a drawn number of `times`, and every
layer draws its own way. After Terry Riley's *In C*, with three cells and two players:

```yaml
title: Three Cells
tempo: 120
defaults: { key: C, mode: major }
layers:
  - name: one
    instrument: marimba
    cells:
      c1: { beats: 1, melody: "e1 e3" }
      c2: { beats: 1.5, melody: "e1 e3 e4" }
      c3: { beats: 2, melody: "q5 er e4" }
    steps:
      - { c1: { times: "2:8" } }
      - { c2: { times: "2:8" } }
      - { c3: { times: "2:8" } }
  - name: two
    instrument: vibraphone
    cells:
      c1: { beats: 1, melody: "e1 e3" }
      c2: { beats: 1.5, melody: "e1 e3 e4" }
      c3: { beats: 2, melody: "q5 er e4" }
    steps:
      - { c1: { times: "2:8" } }
      - { c2: { times: "2:8" } }
      - { c3: { times: "2:8" } }
```

A step can have a [`process`](#material-that-changes-each-pass-process) too, on its melody
or its drums.

### Mix / FX per section

Set volume (CC7), pan (CC10), reverb send (CC91), and chorus send (CC93) per
voice — or the whole drum kit — to push a section forward or back in the mix,
widen/narrow it, or add space, all without swapping soundfonts:

```yaml
sections:
  - name: verse
    keys: "Am, F, C, G"
    mix: { bass: {reverb: 20} }
  - name: solo
    keys: "Dm, G"
    mix: { soprano: {vol: 110, pan: 90, reverb: 90, chorus: 40},
           bass: {vol: 100, pan: 30},
           drums: {reverb: 40} }
```

Keys under `mix` are voice names (`soprano`/`alto`/`tenor`/`bass`), `lead`
or `drums`; values are `vol`/`pan`/`reverb`/`chorus` in the standard MIDI 0–127
range (pan: 0=hard left, 64=centre, 127=hard right). Requires split stems
(the default) for the SATB voices and the lead, same as per-voice `instrument`/`voices`.
A `mix` under `defaults` is the song's own, for every section. A section sends only
what it sets: anything else carries on from before, and at first a part plays where
every take starts it (volume 96, the drums 118, the pan `pan_spread` gives it, no
reverb or chorus).

### Groove: bass locked to the kick, and ghost notes

Two knobs make a section feel more like a real rhythm section:

```yaml
sections:
  - name: groove
    keys: "C, F"
    bass: { style: root, lock_kick: true }
    perc: { main: "qb,eg,qc,eg", ghost_rate: 0.15, ghost_note: c }
```

- **`bass.lock_kick`** times an independent bass line's onsets exactly to
  this section's kick-drum hits, instead of the even `bass.step`
  subdivision — the pitch pattern (`root`/`octaves`/`fifths`/`walking`/`arp`)
  is unchanged, just re-timed. Needs a `bass.style` other than `follow`/
  `none`. Falls back to the step subdivision for any chord slot with no
  kick in its span, so the bass never goes silent — this means a very short
  `chord_length` (many slots) with a sparse kick pattern will show the lock
  in fewer places than a longer `chord_length`.
- **`perc.ghost_rate`** puts low-velocity ghost hits on the empty 16ths of the
  drum pattern, each at that probability. A 16th is empty when no hit starts in
  it, so the ones inside a quarter-note kick count too. `perc.ghost_note`
  picks which drum-map letter (default `c` = snare). `0` (default) is a
  no-op.

A third knob, `perc.pocket`, lays chosen drums back behind the grid without
editing the pattern's tokens — `pocket: {c: 0.03}` delays every snare hit by
0.03 beats (~15 ms at 120 bpm). Delay-only; a hit whose token carries its own
`[to..]` modifier keeps the authored value.

All three are also available on the flat `--keys` CLI path:
`--bass-lock-kick`, `--perc-ghost-rate`, `--perc-ghost-note`,
`--perc-pocket "c:0.03"`.

### Library grooves, drum stages, broken-up chords, dense chords

Everything a groove can do with its drums and chords, a section can too:

```yaml
defaults:
  perc: { main_key: "funk:4/4:med", fill_rate: 0.1 }
sections:
  - name: intro
    keys: "C::maj7, F::maj7"
    perc: { main: "" }                       # no drums here
  - name: build
    keys: "C::maj7, F::maj7"
    beats: 32
    perc:
      stages: ["8:qb,er,eg", "16:qb,eg,qc,eg|sc,sc,sc,sc"]
      fill_rate: "0:0.5"
    chord_interrupters: ["ec,er,sc,sr"]
    chord_fill_rate: 0.3
  - name: wide
    keys: "C::maj9, F::maj9"
    voicing: dense
```

- **`perc.main_key`** plays a groove from `library/percussion_library.json`
  (or the one given with `--perc-lib`) by
  name, with its fills.
- **`perc.stages`** change the drums within a section: each is
  `beats:groove|fill`. **`perc.fill_rate`** written `"0:0.5"` ramps how often fills
  come, from none at the section's start to half the time at its end.
- **`chord_interrupters`** are rhythms that break up the chords, and
  **`chord_fill_rate`** is how often one comes.
- **`voicing: dense`** sounds every chord tone, shared out among the four voices.
  It has no separate bass line. A `melody` still gets the soprano to itself.

A section that chooses its own groove, in any of these ways or with `main`,
replaces the one from `defaults`.

### Feel presets

Instead of tuning swing/ghosts/pocket/bass-lock individually, name a *feel*
— at song level (in `defaults`) or per section:

```yaml
defaults:
  feel: laidback        # tight | laidback | swing | funk

sections:
  - name: verse
    keys: "Am, F, C, G"
  - name: solo
    keys: "Dm, G"
    feel: funk          # this section grooves harder
```

A feel is nothing but a bundle of the raw knobs (`swing`,
`perc.ghost_rate`, `perc.pocket`, `bass.lock_kick` — see `musicgen/feel.py` for the
exact values), applied *between* the engine defaults and your explicit
settings: anything you write out yourself always wins over the preset. A
section's `feel` goes over the song's `defaults`.

`swing` on its own works the same way: for the whole song under `defaults`, or
in one section, where `swing: 0` plays straight in a swung song.

### The pattern

The arrangement layer is where the *evolution* lives: keep `keys` similar across
sections but **change the texture** — instrument, `satb` style, `bass` style, and
especially `perc.fill_rate`, with fills to choose from — so the piece develops rather
than just loops.

## See also
[On the command line: your first song](../tutorials/command-line-2-first-song.md) ·
[Song format](../reference/song-format.md)
