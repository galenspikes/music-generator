# Song format

*Every setting a song file (`songs/*.yml`) can make. For a walk-through, see
[How to create an arrangement](../how-to/create-an-arrangement.md).*

The engine checks a song against this format before it plays. A number past its
limit plays at the nearest one, with a warning:

```text
defaults.swing: 5 is above the maximum, using 0.75.
```

A setting that doesn't exist, or a value it can't take, is an error (`ERR_SONG_002`) that lists
every problem and where it is:

```text
Section 'solo': bass.style: 'wlaking' isn't one of follow, none, root, octaves, fifths, walking, arp. Did you mean 'walking'?
Section 'solo': intrument isn't a setting. Did you mean 'instrument'? …
```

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
| `soundfont` | path to an `.sf2` file | none |
| `length` | `{ seconds: N }`: loop the whole song until it lasts this long (`seconds`: 1 or more) | play once |
| `defaults` | settings for every section (below) | the ground state |
| `sections` | list of sections, played in order | |
| `blocks` | named sections, for `form` to play | |
| `form` | list of block names; `{name: {…}}` changes settings for one occurrence | |

A song has either `sections`, or `blocks` and `form`. `form` wins if both are there.

## Section settings

These go in a section, in a block, or under `defaults`. A section's own setting
wins over the default. `defaults` are laid over the engine's own
(`BASE_DEFAULTS` in `musicgen/arrangement.py`).

| Setting | Value | Default |
|---|---|---|
| `name` | text | `section1`, … |
| `keys` | the chords ([token grammar](token-grammar.md)); every section needs some | |
| `bars` | length in 4/4 bars, 0.25 (one beat) or more | |
| `repeat` | times through the chords, if `bars` isn't set; 0.25 or more | 1 |
| `tempo` | beats per minute, 20–960 | the song's |
| `chord_length` | `w` `h` `q` `e` `s` `t`: whole note to 32nd | `e` |
| `instrument` | short name (`epiano`), General MIDI name, or program 0–127 | `epiano` |
| `voices` | an instrument per voice: `soprano`, `alto`, `tenor`, `bass` | `instrument` |
| `satb` | `static`, `block`, `arpeggio`, `counterpoint` | `static` |
| `counterpoint` | `step`: beats per note, 0.1 or more, for `counterpoint` and `arpeggio`; `suspension_prob` and `anticipation_prob` (0–1), for `counterpoint` | 0.5, 0.3, 0.25 |
| `bass` | `style` (`follow`, `none`, `root`, `octaves`, `fifths`, `walking`, `arp`), `step` (beats, 0.0625 or more), `lock_kick` (true or false) | `follow`, 0.5, false |
| `chords` | list of chord families for bare roots: `triads`, `sevenths`, `ninths`, `extended-chords`, `quartal`, `sus`, `add6`, `lyd-dom`, `chromatic-mediants` | triads, sevenths |
| `chords_order` | `roundrobin` or `random` | `roundrobin` |
| `perc` | the drums (below) | no drums |
| `feel` | `tight`, `laidback`, `swing`, `funk` | none |
| `key` | tonic for `melody` and `lead`, e.g. `Eb` or `Am` | from the chords |
| `mode` | `major`, `minor`, `dorian`, `phrygian`, `lydian`, `mixolydian`, `locrian`, `harmonic_minor`, `melodic_minor` (also `ionian`, `aeolian`) | from the chords |
| `melody` | a tune in scale degrees ([token grammar](token-grammar.md)), replacing the soprano | none |
| `melody_relative` | `key`, or `chord` to refit the tune to each chord | `key` |
| `lead` | a generated hook (below) | none |
| `dynamics` | `intensity`, 0 or more; 1 is normal | 1 |
| `mix` | per voice, `lead` or `drums`: `vol`, `pan`, `reverb`, `chorus` (0–127) | untouched |
| `transition` | `fill` (bars, e.g. `1` or `2bars`) and `crash` (true or false) | a hard cut |

### `perc`

| Setting | Value | Default |
|---|---|---|
| `main` | the groove ([token grammar](token-grammar.md)); `""` for none | none |
| `interrupters` | list of fill patterns | none |
| `fill_rate` | 0–1: how often a fill replaces the groove | 0 |
| `ghost_rate` | 0–1: how often a 16th with no drum hit gets a quiet ghost note | 0 |
| `ghost_note` | the [drum letter](percussion-letters.md) for ghosts | `c` (snare) |
| `pocket` | delay per drum letter, in beats: `{c: 0.03}` | none |

### `lead`

| Setting | Value | Default |
|---|---|---|
| `instrument` | as above | `sax` |
| `motif` | scale degrees; leave out to generate one | generated |
| `density` | 0–1: how busy a generated motif is | 0.5 |
| `rests` | 0–1: how often an answering phrase stays silent | 0.3 |
| `register` | `low`, `mid`, `high` | `high` |

## Whole-song settings

These apply to the whole song, so they only go under `defaults`.

| Setting | Value | Default |
|---|---|---|
| `swing` | 0–0.75: 0 is straight, 0.5 is triplet swing | 0 |
| `pan_spread` | 0–1: stereo width of the voices | 0 |
