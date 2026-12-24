<!-- Written by tools/instrument_reference.py (make controls) from the engine's
     settings: change those, not this file. -->

# The instrument's controls

*Reference — every control in the [instrument](https://galenspikes.github.io/music-generator/app/)'s
**Editor** tab, in the groups it shows them, with what each does, what it takes and
where it starts. The **?** beside a control in the instrument says the same. For a tour
of the instrument, see [Use the web instrument](../how-to/use-the-web-instrument.md).*

A number the engine can't take plays at the nearest one it can, and a warning says so.
Controls marked *not in songs* are greyed out while a song is open: the song sets
them itself. Each control is also a flag of the [command line](cli-reference.md).

## Engine

### bpm

Tempo, in beats per minute: higher is faster.

**Takes:** 40 to 300. **Starts at:** 120. **Command line:** `--bpm`.

### chord len

How long each chord rings before the next: w=whole, h=half, q=quarter, e=eighth, s=sixteenth, t=thirty-second. Shorter = busier.

**Takes:** `w`, `h`, `q`, `e`, `s`, `t`. **Starts at:** `e`. **Command line:** `--chord-length`.

### seconds

How long the piece runs, in seconds. Songs use their own section lengths instead.

**Takes:** 4 to 600. **Starts at:** 60. *Not in songs.* **Command line:** `--seconds`.

### seed

The random seed. Same seed + same settings replays the exact same music; change it for a fresh variation.

**Takes:** 0 to 999999. **Starts at:** 42. **Command line:** `--seed`.

## Harmony

### keys

The chord progression, in the token grammar (e.g. 'C::maj7, A::min9, D::min7, G::13'). The heart of the patch. Cycled to fill the piece; empty holds the home chord (C::maj7). Ignored if random roots is on.

**Starts at:** empty. *Not in songs.* **Command line:** `--keys`.

### random roots

Ignore the keys and shuffle a circle of fifths for the chord roots instead: a new take every run.

**Takes:** on or off. **Starts at:** off. *Not in songs.* **Command line:** `--random-roots`.

### full progression

Play the keys through once and stop, however long that takes up to 600 seconds (with random roots: one shuffled circle of fifths).

**Takes:** on or off. **Starts at:** off. *Not in songs.* **Command line:** `--full-progression`.

### chords

The chord families a bare root (C, Gm) draws from. A root with a recipe (C::maj7) is played as written.

**Takes:** any of `chromatic-mediants`, `extended-chords`, `triads`, `sevenths`, `ninths`, `quartal`, `sus`, `add6`, `lyd-dom`. **Starts at:** `triads`. **Command line:** `--chords`.

### chords order

With several chord families on, how the next one is chosen: random, or roundrobin (cycles through them in turn).

**Takes:** `random`, `roundrobin`. **Starts at:** `random`. **Command line:** `--chords-order`.

### chord interrupters

Rhythm motifs like 'ec,er,sc' that break up the chord changes; how often is the chord fill rate.

**Starts at:** empty. **Command line:** `--chord-interrupters`.

### chord fill rate

0 = every chord plays straight; higher = chord interrupter motifs break up the changes more often.

**Takes:** 0 to 1. **Starts at:** 0. **Command line:** `--chord-fill-rate`.

## Voicing

### instrument

The sound for the harmony: a short name like 'epiano' or 'strings', a General MIDI name, or a program number 0-127.

**Starts at:** `epiano`. **Command line:** `--instrument`.

### voice instrument

A voice's own instrument, e.g. bass=slapbass. Voices: soprano, alto, tenor, bass; the rest use the main instrument. Needs split stems.

**Starts at:** empty. **Command line:** `--voice-instrument`.

### satb style

How the four voices move. Static = hold one voicing while the chord stays (no wobble). Block = re-voice every hit. Counterpoint / arpeggio = flowing, independent melodic lines.

**Takes:** `block`, `static`, `counterpoint`, `arpeggio`. **Starts at:** `static`. **Command line:** `--satb-style`.

### voicing

SATB = clean 4-voice harmony. Dense = sounds every chord tone across the register (lush 11ths/13ths, clusters) on one timbre: richer and more complex.

**Takes:** `satb`, `dense`. **Starts at:** `satb`. **Command line:** `--voicing`.

### counterpoint step

How fast counterpoint and arpeggio lines move, in beats per note: lower is faster and busier.

**Takes:** 0.1 to 2. **Starts at:** 0.5. **Command line:** `--counterpoint-step`.

### counterpoint suspension prob

Chance (0-1) that a counterpoint voice holds its note through a chord change (a suspension) for tension.

**Takes:** 0 to 1. **Starts at:** 0.3. **Command line:** `--counterpoint-suspension-prob`.

### counterpoint anticipation prob

Chance (0-1) that a counterpoint voice moves early into the next chord (an anticipation).

**Takes:** 0 to 1. **Starts at:** 0.25. **Command line:** `--counterpoint-anticipation-prob`.

## Bass

### bass style

How the bass line is built: 'follow' tracks the harmony; root, octaves, fifths, walking and arp are independent lines. 'none' drops the bass entirely (usually the chord's root). Needs split stems.

**Takes:** `follow`, `none`, `root`, `octaves`, `fifths`, `walking`, `arp`. **Starts at:** `follow`. **Command line:** `--bass-style`.

### bass step

Bass note speed, in beats: 0.5 = eighths, 1 = quarters. Ignored when the bass style is 'follow'.

**Takes:** 0.125 to 2. **Starts at:** 0.5. **Command line:** `--bass-step`.

### bass lock kick

Time the bass line to the kick drum instead of the even bass step. Needs a bass style other than 'follow' or 'none'.

**Takes:** on or off. **Starts at:** off. **Command line:** `--bass-lock-kick`.

## Percussion

### perc main

The main drum loop, as tokens (e.g. 'qb, eg, qc, eg'). Empty for no drums.

**Starts at:** empty. **Command line:** `--perc-main`.

### no perc

Silence the percussion entirely, whatever else is set.

**Takes:** on or off. **Starts at:** off. **Command line:** `--no-perc`.

### perc interrupters

Fill motifs like 'sh,sh,skh,sh' that occasionally break up the main loop; how often is the perc fill rate.

**Starts at:** empty. **Command line:** `--perc-interrupters`.

### perc main key

A named groove from the percussion library, instead of typing a pattern.

**Starts at:** empty. **Command line:** `--perc-main-key`.

### perc intr keys

Percussion-library grooves whose fills join the interrupters (e.g. funk:4/4:med).

**Starts at:** empty. **Command line:** `--perc-interrupter-keys`.

### perc stages

Percussion that changes as the piece goes: stages like '16:sh,sh,skh,sh|qk,er,qs,er' (beats:groove|fill) or '16:@funk:4/4:med' (a library groove).

**Starts at:** empty. **Command line:** `--perc-stages`.

### perc fill curve

A ramp 'start:end' (0-1) for the fill rate across the perc stages.

**Starts at:** empty. **Command line:** `--perc-fill-curve`.

### perc ghost rate

Chance (0-1) that a 16th with no drum hit gets a quiet ghost note.

**Takes:** 0 to 1. **Starts at:** 0. **Command line:** `--perc-ghost-rate`.

### perc ghost note

The drum letter for ghost notes (c = snare).

**Starts at:** `c`. **Command line:** `--perc-ghost-note`.

### perc pocket

Lay drums back behind the beat: 'letter:beats[,letter:beats...]', e.g. 'c:0.03' for a laid-back snare.

**Starts at:** empty. **Command line:** `--perc-pocket`.

### perc fill rate

0 = a locked, repeating groove; higher = drums swap in fill motifs more often. 1 = constantly changing.

**Takes:** 0 to 1. **Starts at:** 0. **Command line:** `--perc-fill-rate`.

## Dynamics

### velocity mode chords

How hard chords are struck: uniform (even), random, or human (subtle natural variation). Reach for human on organic jazz or classical.

**Takes:** `uniform`, `random`, `human`. **Starts at:** `uniform`. **Command line:** `--velocity-mode-chords`.

### velocity mode drums

How hard drums are struck: uniform (even), random, or human (subtle natural variation). Human keeps a live-drummer feel; uniform suits electronic grooves.

**Takes:** `uniform`, `random`, `human`. **Starts at:** `uniform`. **Command line:** `--velocity-mode-drums`.

### feel

Sets **swing**, **perc ghost rate**, **perc pocket** and **bass lock kick** to one feel's values. The feel they match is lit; turn one of them and it goes out.

**Takes:** `tight`, `laidback`, `swing` or `funk`. A shortcut, not a setting: a saved groove keeps the values it set, and the command line has no feel. A song file names one with `feel:` ([Song format](song-format.md#section-settings)).

### swing

Delays each off-beat for a swung feel. 0 = straight eighths, 0.5 = triplet swing, 0.75 at most.

**Takes:** 0 to 0.75. **Starts at:** 0. **Command line:** `--swing`.

### pan spread

Spreads the voices across the stereo field. 0 = centred, 1 = wide. Needs split stems.

**Takes:** 0 to 1. **Starts at:** 0. **Command line:** `--pan-spread`.

## Render

### split stems

On = each voice on its own MIDI track and channel (needed for per-voice instruments and an independent bass). Off = merge into one track.

**Takes:** on or off. **Starts at:** on. *Not in songs.* **Command line:** `--split-stems`.
