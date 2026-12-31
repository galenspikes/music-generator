---
description: Every control in the instrument's Editor, what it does, what it takes and where it starts, with its name in a song file and on the command line.
---

<!-- Written by tools/instrument_reference.py (make controls) from the engine's
     settings: change those, not this file. -->

# The instrument's controls

*Reference — every control in the [instrument](https://galenspikes.github.io/music-generator/app/)'s
**Editor** tab, in its modules, with what each does, what it takes, where it starts and
its names in a song file and on the command line. The **?** beside a control in the
instrument says the same. For a tour of the instrument, see
[Use the web instrument](../how-to/use-the-web-instrument.md).*

A number the engine can't take plays at the nearest one it can, and a warning says so.
Controls marked *not in songs* are greyed out while a song is open: the song sets
them itself. Each control is also a flag of the [command line](cli-reference.md).

## Chords

### Chart

The chord progression, as chord tokens (e.g. 'C::maj7, A::min9, D::min7, G::13'). It repeats to fill the piece; empty holds the home chord (C::maj7). Ignored while Shuffle roots is on.

**Starts at:** empty. *Not in songs.* **Command line:** `--keys`.

### Shuffle roots

Ignore Chart and shuffle a circle of fifths for the chord roots instead: a new take every run.

**Takes:** on or off. **Starts at:** off. *Not in songs.* **Command line:** `--random-roots`.

### Play once

Play Chart through once and stop, however long that takes up to 5400 seconds (with Shuffle roots: one shuffled circle of fifths).

**Takes:** on or off. **Starts at:** off. *Not in songs.* **Command line:** `--full-progression`.

### Families

The chord families a bare root (C, Gm) draws from. A root with a recipe (C::maj7) is played as written.

**Takes:** any of `chromatic-mediants`, `extended-chords`, `triads`, `sevenths`, `ninths`, `quartal`, `sus`, `add6`, `lyd-dom`. **Starts at:** `triads`. **In a song file:** `chords`. **Command line:** `--chords`.

### Family order

With several chord families on, how the next one is chosen: random, or roundrobin (cycles through them in turn).

**Takes:** `random`, `roundrobin`. **Starts at:** `random`. **In a song file:** `chords_order`. **Command line:** `--chords-order`.

### Chord length

How long each chord rings before the next: w=whole, h=half, q=quarter, e=eighth, s=sixteenth, t=thirty-second. Shorter = busier.

**Takes:** `w`, `h`, `q`, `e`, `s`, `t`. **Starts at:** `e`. **In a song file:** `chord_length`. **Command line:** `--chord-length`.

### Chord rhythms

Rhythm motifs like 'ec,er,sc' that break up the chord changes; Rhythm rate sets how often.

**Starts at:** empty. **In a song file:** `chord_interrupters`. **Command line:** `--chord-interrupters`.

### Pedal

The sustain pedal, on the voices (and a melody on the soprano's channel), not the lead or the drums. Off: each note stops when it ends. Held: down for the whole section, and across the next if it's held too. Change: lifted at each chord and pressed again a 32nd note later, so the chords join without blurring.

**Takes:** `off`, `held`, `change`. **Starts at:** `off`. **In a song file:** `pedal`. **Command line:** `--pedal`.

### Touch

How hard chords are struck: uniform (even), random, or human (subtle natural variation, a little more on each beat and no beat stronger than another). Reach for human on organic jazz or classical.

**Takes:** `uniform`, `random`, `human`. **Starts at:** `uniform`. **Command line:** `--velocity-mode-chords`.

### Rhythm rate

0 = every chord plays straight; higher = Chord rhythms break up the changes more often.

**Takes:** 0 to 1. **Starts at:** 0. **In a song file:** `chord_fill_rate`. **Command line:** `--chord-fill-rate`.

## Drums

### Pattern

The main drum loop, as tokens (e.g. 'qb, eg, qc, eg'). Empty for no drums.

**Starts at:** empty. **In a song file:** `perc.main`. **Command line:** `--perc-main`.

### Drums switch

Silence the drums, whatever else is set.

**Takes:** on or off. **Starts at:** off. **Command line:** `--no-perc`.

### Fills

Fill motifs like 'sg,sg,sbg,sg' that now and then break up the main pattern; Fill rate sets how often.

**Starts at:** empty. **In a song file:** `perc.interrupters`. **Command line:** `--perc-interrupters`.

### Pattern: library groove

A named groove from the percussion library, instead of typing a pattern.

**Starts at:** empty. **In a song file:** `perc.main_key`. **Command line:** `--perc-main-key`.

### Fills: from a groove

Percussion-library grooves whose fills join Fills (e.g. funk:4/4:med).

**Starts at:** empty. **In a song file:** `perc.interrupter_keys`. **Command line:** `--perc-interrupter-keys`.

### Pattern: stages

Percussion that changes as the piece goes: stages like '16:sg,sg,sbg,sg|qb,er,qc,er' (beats:groove|fill) or '16:@funk:4/4:med' (a library groove).

**Starts at:** empty. **In a song file:** `perc.stages`. **Command line:** `--perc-stages`.

### Ghosts

Chance (0-1) that a 16th with no drum hit gets a quiet ghost note.

**Takes:** 0 to 1. **Starts at:** 0. **In a song file:** `perc.ghost_rate`. **Command line:** `--perc-ghost-rate`.

### Ghost drum

The drum letter for ghost notes (c = snare).

**Starts at:** `c`. **In a song file:** `perc.ghost_note`. **Command line:** `--perc-ghost-note`.

### Pocket

Lay drums back behind the beat: 'letter:beats[,letter:beats...]', e.g. 'c:0.03' for a laid-back snare.

**Starts at:** empty. **In a song file:** `perc.pocket`. **Command line:** `--perc-pocket`.

### Fill rate

0 = a locked, repeating groove; higher = drums swap in fill motifs more often. 1 = constantly changing. Written 'start:end' (0-1 each), it ramps from one to the other.

**Takes:** 0 to 1, or a ramp from a start to an end. **Starts at:** 0. **In a song file:** `perc.fill_rate`. **Command line:** `--perc-fill-rate`.

### Touch

How hard drums are struck: uniform (even), random, or human (subtle natural variation, a little more on each beat and no beat stronger than another: accents are written, [vel+N]). Human keeps a live-drummer feel; uniform suits electronic grooves.

**Takes:** `uniform`, `random`, `human`. **Starts at:** `uniform`. **Command line:** `--velocity-mode-drums`.

## Voices

### Sound

The sound for the harmony: a short name like 'epiano' or 'strings', a General MIDI name, or a program number 0-127.

**Starts at:** `epiano`. **In a song file:** `instrument`. **Command line:** `--instrument`.

### S · A · T · B

A voice's own instrument, e.g. bass=slapbass. Voices: soprano, alto, tenor, bass; one left out plays Sound. Needs Separate tracks.

**Starts at:** empty. **In a song file:** `voices`. **Command line:** `--voice-instrument`.

### Motion

How the four voices move. Static = hold one voicing while the chord stays (no wobble). Block = re-voice every hit. Counterpoint = flowing, independent melodic lines. Arpeggio = one figure through the voices, bass to soprano.

**Takes:** `block`, `static`, `counterpoint`, `arpeggio`. **Starts at:** `static`. **In a song file:** `satb`. **Command line:** `--satb-style`.

### Voicing

SATB = clean 4-voice harmony. Dense = sounds every chord tone across the register (lush 11ths/13ths, clusters) on one timbre: richer and more complex.

**Takes:** `satb`, `dense`. **Starts at:** `satb`. **In a song file:** `voicing`. **Command line:** `--voicing`.

### Line speed

How fast counterpoint and arpeggio lines move, in beats per note: lower is faster and busier.

**Takes:** 0.1 to 2. **Starts at:** 0.5. **In a song file:** `counterpoint.step`. **Command line:** `--counterpoint-step`.

### Suspensions

Chance (0-1) that a counterpoint voice holds its note through a chord change (a suspension) for tension.

**Takes:** 0 to 1. **Starts at:** 0.3. **In a song file:** `counterpoint.suspension_prob`. **Command line:** `--counterpoint-suspension-prob`.

### Anticipations

Chance (0-1) that a counterpoint voice moves early into the next chord (an anticipation).

**Takes:** 0 to 1. **Starts at:** 0.25. **In a song file:** `counterpoint.anticipation_prob`. **Command line:** `--counterpoint-anticipation-prob`.

## Bass

### Style

How the bass line is built: 'follow' is the voicing's own lowest voice, usually the chord's root; root, octaves, fifths, walking and arp are lines of their own; 'none' leaves the bass out. Needs Separate tracks.

**Takes:** `follow`, `none`, `root`, `octaves`, `fifths`, `walking`, `arp`. **Starts at:** `follow`. **In a song file:** `bass.style`. **Command line:** `--bass-style`.

### Step

Bass note speed, in beats: 0.5 = eighths, 1 = quarters. Ignored when Style is 'follow'.

**Takes:** 0.125 to 2. **Starts at:** 0.5. **In a song file:** `bass.step`. **Command line:** `--bass-step`.

### Lock to kick

Time the bass line to the kick drum instead of the even bass step. Needs a Style other than 'follow' or 'none'.

**Takes:** on or off. **Starts at:** off. **In a song file:** `bass.lock_kick`. **Command line:** `--bass-lock-kick`.

## Lead

### Lead switch

Play a lead: a hook on its own channel over the voices, a short motif stated, answered, fitted to the chords and varied across the piece. Needs Separate tracks.

**Takes:** on or off. **Starts at:** off. *Not in songs.* **Command line:** `--lead`.

### Sound

The lead's sound: a short name like 'sax' or 'flute', a General MIDI name, or a program number 0-127.

**Starts at:** `sax`. *Not in songs.* **Command line:** `--lead-instrument`.

### Motif

The lead's motif, in scale degrees (e.g. 'q1 e2 e3 h5'); it comes round as often as it is long. Empty, one is made from the seed, so a new take is a new motif.

**Starts at:** empty. *Not in songs.* **Command line:** `--lead-motif`.

### Busy

How busy a motif made from the seed is: 0 sparse, 1 busy. A written motif keeps its own rhythm.

**Takes:** 0 to 1. **Starts at:** 0.5. *Not in songs.* **Command line:** `--lead-density`.

### Silences

How often an answering phrase stays silent: 0 never, 1 always.

**Takes:** 0 to 1. **Starts at:** 0.3. *Not in songs.* **Command line:** `--lead-rests`.

### Register

Where the lead sits: low (C3-C5), mid (G3-G5) or high (D4-D6).

**Takes:** `low`, `mid`, `high`. **Starts at:** `high`. *Not in songs.* **Command line:** `--lead-register`.

## Feel

### Feel

Sets **Swing**, **Ghosts**, **Pocket** and **Lock to kick** to one feel's values. The feel they match is lit; turn one of them and it goes out.

**Takes:** `tight`, `laidback`, `swing` or `funk`. A shortcut, not a setting: a saved groove keeps the values it set, and the command line has no feel. A song file names one with `feel:` ([Song format](song-format.md#section-settings)).

### Swing

Delays each off-beat for a swung feel. 0 = straight eighths, 0.5 = triplet swing, 0.75 = a dotted eighth and a sixteenth, the most.

**Takes:** 0 to 0.75. **Starts at:** 0. **In a song file:** `swing`. **Command line:** `--swing`.

## Time

### Tempo

Tempo, in beats per minute: higher is faster.

**Takes:** 40 to 300. **Starts at:** 120. *On the top bar, on every tab.* **In a song file:** `tempo`. **Command line:** `--bpm`.

### Length

How long the piece runs, in seconds. Songs use their own section lengths instead.

**Takes:** 4 to 5400. **Starts at:** 60. *Not in songs.* **Command line:** `--seconds`.

### Seed

The random seed. Same seed + same settings replays the exact same music; change it for a fresh variation.

**Takes:** 0 to 999999. **Starts at:** 42. **Command line:** `--seed`.

## Mix

### Channels

The mix: a part's volume, pan, reverb or chorus, from 0 to 127, e.g. drums.vol=66 or soprano.pan=90 (64 is the centre). Parts: soprano, alto, tenor, bass, lead, drums. Left alone, a part plays where it starts: volume 96 (the drums 118), the pan Width gives it, no reverb or chorus. The voices and the lead need Separate tracks.

**Starts at:** empty. **In a song file:** `mix`. **Command line:** `--mix`.

### Separate tracks

On = each voice on its own MIDI track and channel (needed for per-voice instruments and an independent bass). Off = merge into one track.

**Takes:** on or off. **Starts at:** on. *Not in songs.* **Command line:** `--split-stems`.

### Width

Spreads the voices across the stereo field. 0 = centred, 1 = wide. Needs Separate tracks.

**Takes:** 0 to 1. **Starts at:** 0. **In a song file:** `pan_spread`. **Command line:** `--pan-spread`.
