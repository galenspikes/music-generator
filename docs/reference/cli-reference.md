# CLI reference

*Reference — the command-line flags for the generator and the audio render
wrapper. Captured from `--help`; regenerate when flags change. Every generator
flag is defined in `musicgen/settings.py`.*

A number past a setting's limit doesn't stop the render: the nearest limit is
used and a warning says so (`WARNING: swing: 5 is above the maximum, using
0.75.`). A name that doesn't exist, text that can't be read, or a file that
isn't there stops it, with one line saying what's wrong and exit code 2.

Duration codes used by `--chord-length` and throughout the token DSL:
`w`=whole, `h`=half, `q`=quarter, `e`=eighth, `s`=sixteenth, `t`=thirty-second.
See [reference/token-grammar.md](token-grammar.md) for the full grammar.

## `music_generator.py` — generate MIDI

```text
usage: music_generator.py [-h] [--song SONG] [--keys KEYS] [--random-roots]
                          [--full-progression] [--keys-preset KEYS_PRESET]
                          [--vamp CHORDS]
                          [--chords {chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} [{chromatic-mediants,extended-chords,triads,sevenths,ninths,quartal,sus,add6,lyd-dom} ...]]
                          [--chords-order {random,roundrobin}]
                          [--instrument INSTRUMENT]
                          [--voice-instrument VOICE=NAME]
                          [--bass-style {follow,none,root,octaves,fifths,walking,arp}]
                          [--bass-step BASS_STEP] [--bass-lock-kick]
                          [--bpm BPM] [--chord-length {w,h,q,e,s,t}]
                          [--chord-interrupters [CHORD_INTERRUPTERS ...]]
                          [--satb-style {block,static,counterpoint,arpeggio}]
                          [--voicing {satb,dense}]
                          [--counterpoint-step COUNTERPOINT_STEP]
                          [--counterpoint-suspension-prob COUNTERPOINT_SUSPENSION_PROB]
                          [--counterpoint-anticipation-prob COUNTERPOINT_ANTICIPATION_PROB]
                          [--perc-main PERC_MAIN] [--no-perc]
                          [--perc-interrupters [PERC_INTERRUPTERS ...]]
                          [--perc-lib PERC_LIB]
                          [--perc-main-key PERC_MAIN_KEY]
                          [--perc-interrupter-keys [PERC_INTR_KEYS ...]]
                          [--perc-stages [PERC_STAGES ...]]
                          [--perc-fill-curve PERC_FILL_CURVE]
                          [--perc-ghost-rate PERC_GHOST_RATE]
                          [--perc-ghost-note PERC_GHOST_NOTE]
                          [--perc-pocket PERC_POCKET]
                          [--perc-fill-rate PERC_FILL_RATE]
                          [--velocity-mode-chords {uniform,random,human}]
                          [--velocity-mode-drums {uniform,random,human}]
                          [--chord-fill-rate CHORD_FILL_RATE]
                          [--seconds SECONDS] [--out OUT] [--overwrite]
                          [--seed SEED] [--sf2 SF2] [--no-play]
                          [--split-stems] [--no-split-stems] [--swing SWING]
                          [--pan-spread PAN_SPREAD] [--stems]

Harmony + percussion generator (independent parts, SATB, interrupters).

options:
  -h, --help            show this help message and exit
  --song SONG           Path to a song file (YAML): an arrangement of
                        sections. Flags for settings a song also has (tempo,
                        instrument, swing...) replace its defaults; the ones
                        that choose a groove's chords and length don't apply.
  --keys KEYS           The chord progression, in the token grammar (e.g.
                        'C::maj7, A::min9, D::min7, G::13'). The heart of the
                        patch. Cycled to fill the piece; empty holds the home
                        chord (C::maj7). Ignored if random roots is on.
  --random-roots        Ignore the keys and shuffle a circle of fifths for the
                        chord roots instead: a new take every run.
  --full-progression    Play the keys through once and stop, however many
                        seconds that takes (with random roots: one shuffled
                        circle of fifths).
  --keys-preset KEYS_PRESET
                        Name of a progression from library/keys_presets.json.
  --vamp CHORDS         Hold a chord (or a short vamp) literally, e.g. --vamp
                        C::maj7: the home with these chords, the same voicing
                        on every hit and nothing added. Other flags still
                        apply (e.g. add --perc-main ... for drums). Not
                        combinable with --song, --keys, --random-roots,
                        --full-progression or --keys-preset.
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
                        soprano, alto, tenor, bass; the rest use the main
                        instrument. Needs split stems.
  --bass-style {follow,none,root,octaves,fifths,walking,arp}
                        How the bass line is built: 'follow' tracks the
                        harmony; root, octaves, fifths, walking and arp are
                        independent lines. 'none' drops the bass entirely
                        (usually the chord's root). Needs split stems.
  --bass-step BASS_STEP
                        Bass note speed, in beats: 0.5 = eighths, 1 =
                        quarters. Ignored when the bass style is 'follow'.
  --bass-lock-kick      Time the bass line to the kick drum instead of the
                        even bass step. Needs a bass style other than 'follow'
                        or 'none'.
  --bpm BPM             Tempo, in beats per minute: higher is faster.
  --chord-length {w,h,q,e,s,t}
                        How long each chord rings before the next: w=whole,
                        h=half, q=quarter, e=eighth, s=sixteenth, t=thirty-
                        second. Shorter = busier.
  --chord-interrupters [CHORD_INTERRUPTERS ...]
                        Rhythm motifs like 'ec,er,sc' that break up the chord
                        changes; how often is the chord fill rate.
  --satb-style {block,static,counterpoint,arpeggio}
                        How the four voices move. Static = hold one voicing
                        while the chord stays (no wobble). Block = re-voice
                        every hit. Counterpoint / arpeggio = flowing,
                        independent melodic lines.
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
  --perc-main PERC_MAIN
                        The main drum loop, as tokens (e.g. 'qb, eg, qc, eg').
                        Empty for no drums.
  --no-perc             Silence the percussion entirely, whatever else is set.
  --perc-interrupters [PERC_INTERRUPTERS ...]
                        Fill motifs like 'sh,sh,skh,sh' that occasionally
                        break up the main loop; how often is the perc fill
                        rate.
  --perc-lib PERC_LIB   Path to a percussion library (JSON) to use instead of
                        library/percussion_library.json: the grooves you can
                        name, and any drum letters it changes.
  --perc-main-key PERC_MAIN_KEY
                        A named groove from the percussion library, instead of
                        typing a pattern.
  --perc-interrupter-keys [PERC_INTR_KEYS ...]
                        Percussion-library grooves whose fills join the
                        interrupters (e.g. funk:4/4:med).
  --perc-stages [PERC_STAGES ...]
                        Percussion that changes as the piece goes: stages like
                        '16:sh,sh,skh,sh|qk,er,qs,er' (beats:groove|fill) or
                        '16:@funk:4/4:med' (a library groove).
  --perc-fill-curve PERC_FILL_CURVE
                        A ramp 'start:end' (0-1) for the fill rate across the
                        perc stages.
  --perc-ghost-rate PERC_GHOST_RATE
                        Chance (0-1) that a 16th with no drum hit gets a quiet
                        ghost note.
  --perc-ghost-note PERC_GHOST_NOTE
                        The drum letter for ghost notes (c = snare).
  --perc-pocket PERC_POCKET
                        Lay drums back behind the beat:
                        'letter:beats[,letter:beats...]', e.g. 'c:0.03' for a
                        laid-back snare.
  --perc-fill-rate PERC_FILL_RATE
                        0 = a locked, repeating groove; higher = drums swap in
                        fill motifs more often. 1 = constantly changing.
  --velocity-mode-chords {uniform,random,human}
                        How hard chords are struck: uniform (even), random, or
                        human (subtle natural variation). Reach for human on
                        organic jazz or classical.
  --velocity-mode-drums {uniform,random,human}
                        How hard drums are struck: uniform (even), random, or
                        human (subtle natural variation). Human keeps a live-
                        drummer feel; uniform suits electronic grooves.
  --chord-fill-rate CHORD_FILL_RATE
                        0 = every chord plays straight; higher = chord
                        interrupter motifs break up the changes more often.
  --seconds SECONDS     How long the piece runs, in seconds. Songs use their
                        own section lengths instead.
  --out OUT             Name for the output: files go to output/midi/NAME/.
  --overwrite           Silence the warning when the output MIDI path already
                        exists (it is overwritten either way).
  --seed SEED           The random seed. Same seed + same settings replays the
                        exact same music; change it for a fresh variation.
  --sf2 SF2             Path to a SoundFont (.sf2).
  --no-play             Generate MIDI only; do not launch FluidSynth.
  --split-stems         On = each voice on its own MIDI track and channel
                        (needed for per-voice instruments and an independent
                        bass). Off = merge into one track.
  --no-split-stems      Turn off --split-stems.
  --swing SWING         Delays each off-beat for a swung feel. 0 = straight
                        eighths, 0.5 = triplet swing, 0.75 at most.
  --pan-spread PAN_SPREAD
                        Spreads the voices across the stereo field. 0 =
                        centred, 1 = wide. Needs split stems.
  --stems               Also write each voice and the drums as its own MIDI
                        file alongside the main output, for mixing externally.
                        Needs split stems.
```

## `render.py` — generate + render audio

Wrapper over the generator: runs FluidSynth then ffmpeg. Wrapper flags are
consumed here; everything else is forwarded to `music_generator.py`.

```text
usage: render.py [-h] [--sf2 SF2] [--list-soundfonts] [--fx FX]
                 [--chorus-super] [--normalize] [--boost-db BOOST_DB]
                 [--boost-normalize BOOST_AFTER_NORM] [--no-play] [--save-wav]
                 [--output-dir OUTPUT_DIR] [--keep-temporary] [--stems]

Generate MIDI and optionally render/normalize audio.

options:
  -h, --help            show this help message and exit
  --sf2 SF2             SoundFont path, or a bare name resolved against
                        SoundFonts/ (e.g. --sf2 arachno for
                        SoundFonts/arachno.sf2). Default: the song file's own
                        'soundfont', then MuseScore General, which the web
                        instrument starts with.
  --list-soundfonts     List the SoundFonts found in SoundFonts/ and exit.
  --fx FX               Change the effects: dry (no reverb or chorus), chorus-
                        super or lush. Default: none, which sounds like the
                        web instrument.
  --chorus-super
  --normalize           Bring the piece to -14 LUFS with one volume change, so
                        its quiet and loud parts keep their distance; less if
                        its loudest peak would pass -1 dBTP.
  --boost-db BOOST_DB
  --boost-normalize BOOST_AFTER_NORM
  --no-play
  --save-wav
  --output-dir OUTPUT_DIR
  --keep-temporary
  --stems               Also bounce each voice + drums stem MIDI (forwards
                        --stems to the generator) to its own raw WAV alongside
                        the main one, for external mixing. Stems are not
                        independently normalized/boosted — that would destroy
                        the relative balance between them. Needs --save-wav.
```
