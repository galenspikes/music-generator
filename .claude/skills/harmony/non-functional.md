# Non-functional harmony

Chords chosen for their color, spacing or movement. None is the dominant of anything, so
tension has to come from somewhere else: density, register, rhythm, how far the notes have
changed. Without a pull, returning is a matter of recognizing.

| Idea | Write | What holds it together |
|---|---|---|
| Vamp | `C::maj7*8` | staying; everything else becomes the event |
| Mode, two chords | `D::min7, G::7` (dorian), `C::maj, D::maj/C` (lydian), `E::min, F::maj` (phrygian) | the note that names the mode: B, F♯, F |
| Planing | `C::maj9, D::maj9, Bb::maj9, C::maj9` | one shape, moved (Debussy) |
| Diatonic planing | `C::maj7, D::min7, E::min7, F::maj7` | the scale |
| Quartal | `D::quartal, E::quartal, G::quartal` | stacked fourths: no root to speak of |
| Pandiatonic | `C::diatonic_cluster, F::maj9, G::sus2add6` | seven white notes, no hierarchy (Copland) |
| Major-third cycle | `C::maj7, Ab::maj7, E::maj7` | the octave in three; nobody is home |
| Minor-third cycle | `C::7, Eb::7, Gb::7, A::7` | the octave in four; octatonic |
| Whole tone | `C::whole_tone, D::aug` | no semitones, so no leaning |
| Split third | `C::split3`, `C::maj7split3` | major and minor at once |
| Bitonal | `C::petrushka`, `E::augurs` | two centers that don't agree |
| Resonance | `C::messiaen_resonance` | overtones of one bass, as a color |

## Here in particular

- **Planing isn't parallel in four voices.** The engine leads each voice to the nearest note,
  which hides the parallel motion. `voicing: dense` stacks from the root and moves the block.
- **Modes by melody:** a song's `mode` and `melody` name the mode better than any chord.
- **Getting lost gradually:** change one note at a time, `C::maj7, E::maj/C, A::mmaj7/C, F::split3/C`
  goes G–A♭, B–A, E–F. Each step is close, and the sum is far away.
- **Coming back:** with no dominant, use a common tone, a pedal C, the old register or the old
  rhythm. Or bring in one real dominant after minutes without any, and it lands like a wall.
