---
description: Every flag of the command line, which makes MIDI and, with --wav, audio, and what each one takes.
---

# CLI reference

*Reference — the command-line flags of `music_generator.py`, which makes MIDI and,
with `--wav`, audio. Every flag is defined in `musicgen/settings.py`.*

A number past a setting's limit doesn't stop the render: the nearest limit is
used and a warning says so (`WARNING: swing: 5 is above the maximum, using
0.75.`). A name that doesn't exist, text that can't be read, or a file that
isn't there stops it, with one line saying what's wrong and exit code 2. A
misspelled flag or choice names the nearest one (`error: argument --bass-style:
'walkng' isn't one of follow, none, root, octaves, fifths, walking, arp. Did you
mean 'walking'?`).

A setting that can't change anything also says so, and the take is made anyway:
`--bass-step` while the bass follows the chord, a fill rate with no fills to play,
drum settings with no drums, `--keys` with `--song` (`WARNING: bass_step does
nothing while the bass style is follow.`).

Duration codes used by `--chord-length` and throughout the token DSL:
`w`=whole, `h`=half, `q`=quarter, `e`=eighth, `s`=sixteenth, `t`=thirty-second.
See [reference/token-grammar.md](token-grammar.md) for the full grammar.

## `music_generator.py`

```text
usage: music_generator.py [-h] [--song SONG] [--keys KEYS] [--random-roots]
                          [--full-progression] [--vamp CHORDS]
                          [--chords {chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} [{chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} ...]]
                          [--chords-order {random,roundrobin}]
                          [--instrument INSTRUMENT]
                          [--voice-instrument VOICE=NAME]
                          [--bass-style {follow,none,root,octaves,fifths,walking,arp}]
                          [--bass-step BASS_STEP] [--bass-lock-kick]
                          [--bpm BPM] [--chord-length {w,h,q,e,s,t}]
                          [--chord-interrupters [CHORD_INTERRUPTERS ...]]
                          [--pedal {off,held,change}]
                          [--satb-style {block,static,counterpoint,arpeggio}]
                          [--voicing {satb,dense}]
                          [--counterpoint-step COUNTERPOINT_STEP]
                          [--counterpoint-suspension-prob COUNTERPOINT_SUSPENSION_PROB]
                          [--counterpoint-anticipation-prob COUNTERPOINT_ANTICIPATION_PROB]
                          [--lead] [--lead-instrument LEAD_INSTRUMENT]
                          [--lead-motif LEAD_MOTIF]
                          [--lead-density LEAD_DENSITY]
                          [--lead-rests LEAD_RESTS]
                          [--lead-register {low,mid,high}]
                          [--perc-main PERC_MAIN] [--no-perc]
                          [--perc-interrupters [PERC_INTERRUPTERS ...]]
                          [--perc-lib PERC_LIB]
                          [--perc-main-key PERC_MAIN_KEY]
                          [--perc-interrupter-keys [PERC_INTR_KEYS ...]]
                          [--perc-stages [PERC_STAGES ...]]
                          [--perc-ghost-rate PERC_GHOST_RATE]
                          [--perc-ghost-note PERC_GHOST_NOTE]
                          [--perc-pocket PERC_POCKET]
                          [--perc-fill-rate N or START:END]
                          [--velocity-mode-chords {uniform,random,human}]
                          [--velocity-mode-drums {uniform,random,human}]
                          [--chord-fill-rate CHORD_FILL_RATE]
                          [--seconds SECONDS] [--out OUT] [--seed SEED]
                          [--wav] [--normalize] [--no-normalize] [--play]
                          [--port NAME] [--sf2 SF2] [--mix PART.SEND=VALUE]
                          [--split-stems] [--no-split-stems] [--swing SWING]
                          [--pan-spread PAN_SPREAD] [--stems]

Harmony + percussion generator (independent parts, SATB, interrupters).

options:
  -h, --help            show this help message and exit
  --song SONG           Path to a song file (YAML): an arrangement of
                        sections. Flags for settings a song also has (tempo,
                        instrument, swing...) replace its defaults; the ones
                        that choose a groove's chords and length don't apply.
  --keys KEYS           The chord progression, as chord tokens (e.g. 'C::maj7,
                        A::min9, D::min7, G::13'). It repeats to fill the
                        piece; empty holds the home chord (C::maj7). Ignored
                        while --random-roots is on.
  --random-roots        Ignore --keys and shuffle a circle of fifths for the
                        chord roots instead: a new take every run.
  --full-progression    Play --keys through once and stop, however long that
                        takes up to 5400 seconds (with --random-roots: one
                        shuffled circle of fifths).
  --vamp CHORDS         Hold a chord (or a short vamp) literally, e.g. --vamp
                        C::maj7: the home with these chords, the same voicing
                        on every hit and nothing added. Other flags still
                        apply (e.g. add --perc-main ... for drums). Not
                        combinable with --song, --keys, --random-roots or
                        --full-progression.
  --chords {chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} [{chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} ...]
                        The chord families a bare root (C, Gm) draws from. A
                        root with a recipe (C::maj7) is played as written.
  --chords-order {random,roundrobin}
                        With several chord families on, how the next one is
                        chosen: random, or roundrobin (cycles through them in
                        turn).
  --instrument INSTRUMENT
                        The sound for the harmony: a short name like 'epiano'
                        or 'strings', a General MIDI name, or a program number
                        0-127.
  --voice-instrument VOICE=NAME
                        A voice's own instrument, e.g. bass=slapbass. Voices:
                        soprano, alto, tenor, bass; one left out plays
                        --instrument. Needs --split-stems.
  --bass-style {follow,none,root,octaves,fifths,walking,arp}
                        How the bass line is built: 'follow' is the voicing's
                        own lowest voice, usually the chord's root; root,
                        octaves, fifths, walking and arp are lines of their
                        own; 'none' leaves the bass out. Needs --split-stems.
  --bass-step BASS_STEP
                        Bass note speed, in beats: 0.5 = eighths, 1 =
                        quarters. Ignored when --bass-style is 'follow'.
  --bass-lock-kick      Time the bass line to the kick drum instead of the
                        even bass step. Needs a --bass-style other than
                        'follow' or 'none'.
  --bpm BPM             Tempo, in beats per minute: higher is faster.
  --chord-length {w,h,q,e,s,t}
                        How long each chord rings before the next: w=whole,
                        h=half, q=quarter, e=eighth, s=sixteenth,
                        t=thirty-second. Shorter = busier.
  --chord-interrupters [CHORD_INTERRUPTERS ...]
                        Rhythm motifs like 'ec,er,sc' that break up the chord
                        changes; --chord-fill-rate sets how often.
  --pedal {off,held,change}
                        The sustain pedal, on the voices (and a melody on the
                        soprano's channel), not the lead or the drums. Off:
                        each note stops when it ends. Held: down for the whole
                        section, and across the next if it's held too. Change:
                        lifted at each chord and pressed again a 32nd note
                        later, so the chords join without blurring.
  --satb-style {block,static,counterpoint,arpeggio}
                        How the four voices move. Static = hold one voicing
                        while the chord stays (no wobble). Block = re-voice
                        every hit. Counterpoint = flowing, independent melodic
                        lines. Arpeggio = one figure through the voices, bass
                        to soprano.
  --voicing {satb,dense}
                        SATB = clean 4-voice harmony. Dense = sounds every
                        chord tone across the register (lush 11ths/13ths,
                        clusters) on one timbre: richer and more complex.
  --counterpoint-step COUNTERPOINT_STEP
                        How fast counterpoint and arpeggio lines move, in
                        beats per note: lower is faster and busier.
  --counterpoint-suspension-prob COUNTERPOINT_SUSPENSION_PROB
                        Chance (0-1) that a counterpoint voice holds its note
                        through a chord change (a suspension) for tension.
  --counterpoint-anticipation-prob COUNTERPOINT_ANTICIPATION_PROB
                        Chance (0-1) that a counterpoint voice moves early
                        into the next chord (an anticipation).
  --lead                Play a lead: a hook on its own channel over the
                        voices, a short motif stated, answered, fitted to the
                        chords and varied across the piece. Needs
                        --split-stems.
  --lead-instrument LEAD_INSTRUMENT
                        The lead's sound: a short name like 'sax' or 'flute',
                        a General MIDI name, or a program number 0-127.
  --lead-motif LEAD_MOTIF
                        The lead's motif, in scale degrees (e.g. 'q1 e2 e3
                        h5'); it comes round as often as it is long. Empty,
                        one is made from the seed, so a new take is a new
                        motif.
  --lead-density LEAD_DENSITY
                        How busy a motif made from the seed is: 0 sparse, 1
                        busy. A written motif keeps its own rhythm.
  --lead-rests LEAD_RESTS
                        How often an answering phrase stays silent: 0 never, 1
                        always.
  --lead-register {low,mid,high}
                        Where the lead sits: low (C3-C5), mid (G3-G5) or high
                        (D4-D6).
  --perc-main PERC_MAIN
                        The main drum loop, as tokens (e.g. 'qb, eg, qc, eg').
                        Empty for no drums.
  --no-perc             Silence the drums, whatever else is set.
  --perc-interrupters [PERC_INTERRUPTERS ...]
                        Fill motifs like 'sg,sg,sbg,sg' that now and then
                        break up the main pattern; --perc-fill-rate sets how
                        often.
  --perc-lib PERC_LIB   Path to a percussion library (JSON) to use instead of
                        library/percussion_library.json: the grooves you can
                        name, and any drum letters it changes.
  --perc-main-key PERC_MAIN_KEY
                        A named groove from the percussion library, instead of
                        typing a pattern.
  --perc-interrupter-keys [PERC_INTR_KEYS ...]
                        Percussion-library grooves whose fills join
                        --perc-interrupters (e.g. funk:4/4:med).
  --perc-stages [PERC_STAGES ...]
                        Percussion that changes as the piece goes: stages like
                        '16:sg,sg,sbg,sg|qb,er,qc,er' (beats:groove|fill) or
                        '16:@funk:4/4:med' (a library groove).
  --perc-ghost-rate PERC_GHOST_RATE
                        Chance (0-1) that a 16th with no drum hit gets a quiet
                        ghost note.
  --perc-ghost-note PERC_GHOST_NOTE
                        The drum letter for ghost notes (c = snare).
  --perc-pocket PERC_POCKET
                        Lay drums back behind the beat:
                        'letter:beats[,letter:beats...]', e.g. 'c:0.03' for a
                        laid-back snare.
  --perc-fill-rate N or START:END
                        0 = a locked, repeating groove; higher = drums swap in
                        fill motifs more often. 1 = constantly changing.
                        Written 'start:end' (0-1 each), it ramps from one to
                        the other.
  --velocity-mode-chords {uniform,random,human}
                        How hard chords are struck: uniform (even), random, or
                        human (subtle natural variation, a little more on each
                        beat and no beat stronger than another). Reach for
                        human on organic jazz or classical.
  --velocity-mode-drums {uniform,random,human}
                        How hard drums are struck: uniform (even), random, or
                        human (subtle natural variation, a little more on each
                        beat and no beat stronger than another: accents are
                        written, [vel+N]). Human keeps a live-drummer feel;
                        uniform suits electronic grooves.
  --chord-fill-rate CHORD_FILL_RATE
                        0 = every chord plays straight; higher =
                        --chord-interrupters break up the changes more often.
  --seconds SECONDS     How long the piece runs, in seconds. Songs use their
                        own section lengths instead.
  --out OUT             Name for the output: files go to output/midi/NAME/,
                        one per take, named with the time it was made.
  --seed SEED           The random seed. Same seed + same settings replays the
                        exact same music; change it for a fresh variation.
  --wav                 Also write the take as audio,
                        output/audio/NAME/<take>.wav: the web instrument's
                        sound, made louder by --normalize unless
                        --no-normalize (needs FluidSynth).
  --normalize           Write --wav's audio at -14 LUFS, or as near as its
                        peaks allow, with one volume change for the whole
                        piece so its quiet and loud parts keep their distance
                        (needs ffmpeg). On by default; --no-normalize writes
                        it as loud as the web instrument plays it.
  --no-normalize        Turn off --normalize.
  --play                Play the take when it's made, the way the web
                        instrument does.
  --port NAME           Play the take, once it's made, to a MIDI output port:
                        the first whose name contains NAME, case ignored (iac,
                        loopmidi), on the take's own channels and at its
                        tempo. Whatever receives it brings its own sounds.
                        Needs python-rtmidi (requirements-live.txt).
  --sf2 SF2             The SoundFont for --wav and --play: a path, or a name
                        in SoundFonts/. Default: the song file's own, else
                        MuseScore General, the web instrument's.
  --mix PART.SEND=VALUE
                        The mix: a part's volume, pan, reverb or chorus, from
                        0 to 127, e.g. drums.vol=66 or soprano.pan=90 (64 is
                        the centre). Parts: soprano, alto, tenor, bass, lead,
                        drums. Left alone, a part plays where it starts:
                        volume 96 (the drums 118), the pan --pan-spread gives
                        it, no reverb or chorus. The voices and the lead need
                        --split-stems.
  --split-stems         On = each voice on its own MIDI track and channel
                        (needed for per-voice instruments and an independent
                        bass). Off = merge into one track.
  --no-split-stems      Turn off --split-stems.
  --swing SWING         Delays each off-beat for a swung feel. 0 = straight
                        eighths, 0.5 = triplet swing, 0.75 = a dotted eighth
                        and a sixteenth, the most.
  --pan-spread PAN_SPREAD
                        Spreads the voices across the stereo field. 0 =
                        centred, 1 = wide. Needs --split-stems.
  --stems               Also write each part that plays (a voice, the drums,
                        the lead) as its own MIDI file alongside the main
                        output, and with --wav its own WAV, for mixing
                        externally. Needs --split-stems.
```
