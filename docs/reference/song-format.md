---
description: Every setting a song file can make, for the whole song and for each of its sections.
---

# Song format

*Every setting a song file (`songs/*.yml`) can make. For a walk-through, see
[How to create an arrangement](../how-to/create-an-arrangement.md).*

The engine checks a song against this format before it plays. A number past its
limit plays at the nearest one, with a warning:

```text
defaults.swing: 5 is above the maximum, using 0.75.
```

So does a setting that can't change anything where it's written: one a section sets for
itself, or one under `defaults` that does nothing in every section it reaches.

```text
bass.lock_kick does nothing while bass.style is follow, in section verse.
satb does nothing while the voicing is dense, in sections intro, outro.
```

A setting that doesn't exist, a value it can't take, or a typo in its chords, melody or
drums is an error (`ERR_SONG_002`) that lists every problem and where it is:

```text
Section 'solo': bass.style: 'wlaking' isn't one of follow, none, root, octaves, fifths, walking, arp. Did you mean 'walking'?
Section 'solo': intrument isn't a setting. Did you mean 'instrument'?
Section 'solo': keys: Unknown chord recipe 'mni9' in token 'A::mni9'. Did you mean 'min9'?
Section 'solo': perc.main: Unknown drum letter '!' in token 'q!'. Letters here: …
```

A song reads as YAML 1.2 does: a bare `2:6` or `1:0` is the text it looks like, a range
or a [path](#paths), and `on`, `off`, `yes` and `no` are words; only `true` and `false`
are true and false. Drum patterns and chords with commas still go in quotes inside
`{ … }`.

The settings a song shares with the command line and the web rack, with their
limits and defaults, are defined in `musicgen/settings.py`, and the rest in
`musicgen/song_schema.py`; `tests/test_song_schema.py`
checks that this page names every setting.

## Top level

| Setting | Value | Default |
|---|---|---|
| `title` | text | `untitled` |
| `description` | text, shown in the library | none |
| `tempo` | beats per minute, 20–960 | 120 |
| `soundfont` | path to an `.sf2` or `.sf3` file, or its name in `SoundFonts/`, for `--wav` and `--play` | MuseScore General |
| `length` | `{ seconds: N }`: loop the whole song until it lasts this long, or stop it there if it's longer (`seconds`: 1 to 5400; past 5400 is moved to 5400 with a warning) | play once |
| `defaults` | settings for every section (below) | the ground state |
| `sections` | list of sections, played in order | |
| `blocks` | named sections, for `form` to play | |
| `form` | what plays, in order: block names, and rules that draw it each take ([below](#form)) | |
| `layers` | parts on their own timeline, beside the sections ([below](#layers)) | none |

A song has either `sections`, or `blocks` and `form`. `form` wins if both are there. A song
of only `layers` needs neither.

## Form

`form` lists what plays, in order. It can be written out, or set going by a rule that
draws it each take. Each entry is one of:

| Entry | Plays |
|---|---|
| `verse` | the block |
| `{verse: {tempo: 130}}` | the block, with these settings laid over it this once |
| `{verse: {times: 3}}` | the block three times in a row; `times: "2:6"` draws how many, 1 to 9999 |
| `{choose: [verse, bridge]}` | one of them; `{choose: {verse: 3, bridge: 1}}` draws each as often as its weight |
| `{shuffle: [a, b, c, d]}` | each of them once, in a drawn order |
| `{walk: {from: a, moves: {a: [b, c], b: [a], c: [a, b]}, steps: 24}}` | from block to block, each move drawn from where it is (a list, or `{block: weight}`) |

- **Entries nest.** `choose` and `shuffle` take entries, so a `choose` among blocks with
  `times`, or a `shuffle` inside a written form, reads as it says.
- **A walk** ends after `steps` blocks, the first one included (1 to 9999), or with
  `until: { seconds: N }` once N seconds have played, the last block whole. Every block it
  can reach needs its own moves.
- **Each take draws its own form,** from a source of the form's own made from the seed:
  the same seed gives the same form, and a form that draws nothing plays exactly as it
  would written out. With `length`, each pass round the song draws again.
- **Names.** Each occurrence is named after its block: `verse`, then `verse-2`, `verse-3`.
- **Mistakes** are told in the song's way: a block that isn't there gets the nearest name,
  a range written backwards is turned round with a warning, and a walk with no end, or a
  move to a block that isn't there, is an error.

The instrument opens a form that draws as it is, and its Song tab lists the sections of
the take that's playing; a form that draws nothing opens written out as its sections.

However it's written, a song plays for an hour and a half at most: one whose sections add
up to more stops at 5400 seconds, with a warning.

## Section settings

These go in a section, in a block, or under `defaults`. A section's own setting
wins over the default. `defaults` are laid over the engine's own
(`BASE_DEFAULTS` in `musicgen/arrangement.py`).

| Setting | Value | Default |
|---|---|---|
| `name` | text | `section1`, … |
| `keys` | the chords ([token grammar](token-grammar.md)); every section needs some | |
| `beats` | length in beats, 1 to 40000; past that is moved to 40000 with a warning. There are no bars: a meter comes only from what the song writes | |
| `repeat` | times through the chords, if `beats` isn't set (beside `beats` it does nothing, and says so); 0.25 to 9999 | 1 |
| `tempo` | beats per minute, 20–960 | the song's |
| `chord_length` | `w` `h` `q` `e` `s` `t` (whole note to 32nd); in a section, also a number of beats, 0.125 to 40000, or a fraction in quotes: `"2/3"` puts chords in triplets | `e` |
| `instrument` | short name (`epiano`), General MIDI name, or program 0–127 | `epiano` |
| `voices` | an instrument per voice: `soprano`, `alto`, `tenor`, `bass` | `instrument` |
| `satb` | `static`, `block`, `arpeggio`, `counterpoint` | `static` |
| `counterpoint` | `step`: beats per note, 0.1 or more (a fraction too, like `"2/3"`), for `counterpoint` and `arpeggio`; `suspension_prob` and `anticipation_prob` (0–1), for `counterpoint` | 0.5, 0.3, 0.25 |
| `bass` | `style` (`follow`, `none`, `root`, `octaves`, `fifths`, `walking`, `arp`), `step` (beats, 0.0625 or more, or a fraction, like `"2/3"`), `lock_kick` (true or false) | `follow`, 0.5, false |
| `voicing` | `satb`, or `dense`: every chord tone across the register, shared out among the four voices. `satb` and `bass` then play no part | `satb` |
| `chord_interrupters` | list of rhythm motifs, like `ec,er,sc` (`c` plays the chord, `r` rests), that break up the chords | none |
| `chord_fill_rate` | 0–1: how often one of those motifs replaces a straight chord | 0 |
| `pedal` | the sustain pedal, on the voices and a melody, not the lead or the drums: `off`; `held`, down for the whole section and across the next if it's held too; `change`, lifted at each chord and pressed again a 32nd note later. Held to the end of the song, it comes up two seconds after the last note | `off` |
| `chords` | list of chord families for bare roots: `triads`, `sevenths`, `ninths`, `extended-chords`, `quartal`, `sus`, `add6`, `lyd-dom`, `chromatic-mediants` | triads, sevenths |
| `chords_order` | `roundrobin` or `random` | `roundrobin` |
| `perc` | the drums (below) | no drums |
| `feel` | `tight`, `laidback`, `swing`, `funk` | none |
| `swing` | 0–0.75: 0 is straight, 0.5 is triplet swing, 0.75 a dotted eighth and a sixteenth | 0 |
| `key` | tonic for `melody` and `lead`, e.g. `Eb` or `Am` | from the chords |
| `mode` | `major`, `minor`, `dorian`, `phrygian`, `lydian`, `mixolydian`, `locrian`, `harmonic_minor`, `melodic_minor` (also `ionian`, `aeolian`) | from the chords |
| `melody` | a tune in scale degrees ([token grammar](token-grammar.md)), replacing the soprano | none |
| `melody_relative` | `key`, or `chord` to refit the tune to each chord | `key` |
| `lead` | a generated hook (below) | none |
| `dynamics` | `intensity`, 0 or more; 1 is normal | 1 |
| `mix` | per voice, `lead` or `drums`: `vol`, `pan`, `reverb`, `chorus` (0–127) | carries on; at first volume 96 (drums 118), the `pan_spread` pan, no reverb or chorus |
| `transition` | `fill` (beats, e.g. `4` or `8beats`) and `crash` (true or false) | a hard cut |
| `process` | the melody, the chords or the drums changed each pass (below); in a section or a block, not under `defaults` | none |

### `perc`

| Setting | Value | Default |
|---|---|---|
| `main` | the groove ([token grammar](token-grammar.md)); `""` for none | none |
| `main_key` | a groove from the percussion library, like `funk:4/4:med`, in place of `main`; its fills join `interrupters` | none |
| `stages` | list of grooves that follow each other within the section: `beats:groove`, or `beats:groove\|fill`, where a groove can be `@funk:4/4:med`. After the last one, `main` plays | none |
| `interrupters` | list of fill patterns | none |
| `interrupter_keys` | list of library grooves whose fills join `interrupters` | none |
| `fill_rate` | 0–1: how often a fill replaces the groove; a [path](#paths) ramps it | 0 |
| `ghost_rate` | 0–1: how often a 16th with no drum hit gets a quiet ghost note | 0 |
| `ghost_note` | the [drum letter](percussion-letters.md) for ghosts | `c` (snare) |
| `pocket` | delay per drum letter, in beats: `{c: 0.03}` | none |

`stages` win over `main_key`, which wins over `main`. A section that chooses a
groove any of these ways replaces the one it would get from `defaults`, so
`perc: { main: "" }` always silences a section's drums.

The library's grooves are in `library/percussion_library.json`.

### `lead`

| Setting | Value | Default |
|---|---|---|
| `instrument` | as above | `sax` |
| `motif` | scale degrees; leave out to generate one | generated |
| `density` | 0–1: how busy a generated motif is | 0.5 |
| `rests` | 0–1: how often an answering phrase stays silent | 0.3 |
| `register` | `low`, `mid`, `high` | `high` |

### `process`

A process changes one material each time it comes round, as in Philip Glass's additive
figures or Steve Reich's phasing patterns. It counts the material in items: a melody's
notes, the chart's chords, or the main drum pattern's slots (rests count too).

| Setting | Value | Default |
|---|---|---|
| `on` | `melody`, `keys` (the chord chart) or `drums` (the `main` pattern) | |
| `kind` | `add`, `subtract` or `rotate` | |
| `from` | `add` starts with this many items and `subtract` ends with them; 1 to 9999 | 1 |
| `step` | items added, taken away, or rotated each pass; 1 to 9999 | 1 |
| `back` | `add` and `subtract` only: true goes back again to where it started | false |
| `times` | each pass plays its figure this many times round; 1 to 9999 | 1 |
| `beats` | or each pass lasts this many beats, its figure repeated and cut there | |

- **`add`** plays the first `from` items, then `step` more each pass until the material
  is whole. **`subtract`** goes the other way, from whole down to `from`.
- **`rotate`** starts `step` items later each pass, the start wrapping round, until the
  figure is back where it began. Against parts that don't rotate, it shifts.
- **How long it lasts.** A section with a process and no `beats` or `repeat` lasts one
  run of it. With a written length, `rotate` carries on round and the others hold their
  last figure until the section ends.
- A `keys` process plays one pass of the chart, as written, changed pass by pass: bare
  roots choose their chords once. A pass of `beats` ends with the chord that sounds
  across its end.
- A `drums` process can't share a section with `stages`, and `--no-perc` drops it
  (the section keeps the length the process gave it).

*Additive Melody*'s 13 sections, written as one. The melody is the same, note for note;
the bass's arpeggio runs on through the one section where it started again at each of the
13. `beats: 108` holds the last figure four beats longer, as the song's last section does:

```yaml
sections:
- name: additive
  beats: 108
  keys: A::min*4, F::maj/A*4, D::min/A*4, E::sus4/A*2, E::maj/A*2, D::min/A*2, F::maj/A*4, A::min*5
  melody: e1 e2 e3 e4 e5 e6 e7 e1'
  process: { on: melody, kind: add, from: 2, back: true, beats: 8 }
```

## Paths

Some settings can move. Written as a path, `"start:end"`, a setting goes in a straight line
from `start` on the section's first beat to `end` on its last:

```yaml
- name: rising
  beats: 64
  tempo: "72:92"                    # speeds up, a little at a time
  chord_length: "e:w"               # chords lengthen from an eighth to a whole note
  dynamics: { intensity: "0.6:1.2" }
  mix: { soprano: { reverb: "0:90" } }
```

These can move:

| Setting | How often it changes |
|---|---|
| `tempo` | every quarter beat |
| `swing` | at each note |
| `chord_length` | each chord is as long as the path says where it starts |
| `chord_fill_rate` | at each chord |
| `dynamics.intensity` | at each note |
| `mix` (every send of every part) | at each whole number, so a send moves under a held note |
| `perc.fill_rate` | each time the groove comes round |
| `perc.ghost_rate` | at each 16th |
| `lead.density` | when the motif comes round again: a new one, as busy as the path says by then |
| `lead.rests` | at each answering phrase |
| `counterpoint.step` | at each note |
| `counterpoint.suspension_prob`, `counterpoint.anticipation_prob` | at each chord |
| `bass.step` | at each note |

Each end is checked as the number it stands for, and one past a limit plays at the
nearest, with a warning. A path goes in a section, a block or a form entry; `defaults`
and layers hold one value, and a setting not in the table can't move. A `chord_length`
that moves needs the section's `beats`. Where `length` cuts a section short, its paths
still run across its written length, so they stop partway.

## Layers

A layer is a part that runs beside the sections on a timeline of its own. It plays from
the song's start, step after step, whatever section is sounding, and loops each step's
material at the material's own length: a 17-beat tune comes round every 17 beats, through
every section change. When its steps run out it is silent, and it stops where the song
ends. With `length`, it starts again with each pass through the sections.

```yaml
layers:
  - name: bells
    instrument: vibraphone
    mix: { pan: 30, reverb: 70 }
    steps:
      - beats: 240
        melody: "q5 er q3 h1' w.r h4 er q2 qr"     # 15 beats, round and round
  - name: hand drum
    steps:
      - beats: 64
        perc: { main: "eb,er,ew,er,ew,es,es" }      # 3.5 beats, round and round
      - beats: 32                                   # silence
      - beats: 96
        perc: { main: "eb,er,ew,ew,er", interrupters: ["ew,ew,ew,ew,ew"], fill_rate: 0.2 }
```

| Setting | Value | Default |
|---|---|---|
| `name` | text, different for each layer and from the song's own parts (`soprano`, `alto`, `tenor`, `bass`, `lead`, `drums`) | |
| `instrument` | as for a section, for a layer that plays a melody | the song's `instrument` |
| `mix` | `vol`, `pan`, `reverb`, `chorus` (0–127), from its start | volume 96, centred, no reverb or chorus |
| `key`, `mode`, `melody_relative` | as for a section, for each of its steps that doesn't say | the section's under each note |
| `cells` | steps by name, `{name: step}`, for `steps` to play as a form plays blocks | none |
| `steps` | list of steps, played one after another; also cells by name and the form's rules (below) | |

Each step:

| Setting | Value | Default |
|---|---|---|
| `beats` | how long it plays, 0.125 to 40000 | needed, unless it has a `process` |
| `melody` | a tune in scale degrees ([token grammar](token-grammar.md)), in the soprano's range | |
| `perc` | drums, as for a section ([`perc`](#perc)) | |
| `process` | its melody or drums changed each pass, as for a section ([`process`](#process)); with no `beats`, the step lasts one run | none |
| `key`, `mode`, `melody_relative` | as for a section | the layer's |

A step plays a `melody`, or `perc`, or neither, for a silence. A late start is a silent step
first, or a rest at the front of the material. A layer plays a melody or drums, not both.

- **Steps set going by a rule.** `steps` take what a [form](#form) takes: a step written in
  place (with `times` among its settings), a cell's name, `{cell: {times: "2:8"}}`,
  `choose`, `shuffle` and `walk` among cells. Each layer draws its steps from a source of
  its own, once a take, so layers on the same cells part company. A walk `until` a time
  counts at the song's tempo. Four layers on the same cells:

  ```yaml
  layers:
    - name: one
      instrument: marimba
      cells: &cells
        c1: { beats: 1, melody: "e1 e3" }
        c2: { beats: 1.5, melody: "e1 e3 e4" }
        c3: { beats: 2, melody: "q5 er e4" }
      steps: &steps
        - { c1: { times: "2:8" } }
        - { c2: { times: "2:8" } }
        - { c3: { times: "2:8" } }
    - { name: two, instrument: vibraphone, cells: *cells, steps: *steps }
  ```

- **Key.** A melody takes the key and mode of the section sounding under each note, and with
  `melody_relative: chord` its chord, unless the step or the layer names a `key` or `mode`.
- **Channels.** Each melodic layer has a MIDI channel of its own, in the order the song lists
  them; ten are free (5–8 and 10–15), so a song can have ten melodic layers. Drum layers
  play on the drum channel with the drums' instrument and `mix`, as many as you like.
- **Chance.** Each layer draws from a random source of its own, made from the seed and its
  name. Adding, removing or reordering a layer changes nothing else the song plays.
- **Swing and dynamics** are those of the section sounding under it.
- **A song of only layers** lasts as long as its longest layer, or loops them all to its
  `length`. Its melodies take the key and mode from `defaults`, else C major, and its swing,
  dynamics and drums' mix too.
- **Stems.** With `--stems`, each layer is a file of its own, named after it.

## Whole-song settings

This applies to the whole song, so it only goes under `defaults`.

| Setting | Value | Default |
|---|---|---|
| `pan_spread` | 0–1: stereo width of the voices | 0 |
