# Jazz harmony

Function, with sevenths as the plain form and color on top. Examples are in C.

## The frame

- Major: `D::min9, G::13, C::maj9`. Minor: `D::m7b5, G::7b9, C::mmaj7`.
- Turnaround: `C::maj7, A::7b9, D::min7, G::7`.
- Third and seventh carry it. They swap by semitone down the circle: F–C, F–B, E–B.
- **Backdoor:** `F::min7, Bb::9, C::maj7`. It comes home from the flat side, gently.
- **Tritone substitute:** `D::min9, Db::7#11, C::maj9`. Same tritone, bass by semitone.

## Altered ninths

The natural ninth of G7 is A. Bend it and the chord leans on the next one harder.

| Chord | Write | Ninth | Goes by | Sound and source |
|---|---|---|---|---|
| G7(♭9) | `G::7b9` | A♭ | A♭ falls to G, the fifth of C | a diminished seventh over a bass; major or minor home |
| G7(♯9) | `G::7#9` | B♭ beside B | B♭ falls to A♭, or A, or G | bluesy if it stays, bitter if it goes to minor |
| G7alt | `G::7alt` | both, with ♭5 and ♯5 | everything by semitone | A♭ melodic minor over G; like D♭7 with G in the bass |
| G7(♭9♭13) | `Ab::minadd6/G` | A♭ and E♭ | A♭–G, and E♭ stays | the dominant of C minor |
| G7sus4(♭9) | `F::minadd6/G` | A♭ beside C | C falls to B, or nothing moves | phrygian; dark without hurrying |

**The ninth is a suspension in disguise.** Over a G bass the top can fall B♭–A♭ and on to the
G of C: ♯9, ♭9, home. Prepare the B♭ in the chord before (`C::min7`, `G::min7`, `Bb::maj7`) and
it's a held note that has to come down. In four voices the engine may hand those notes to
different voices, so for one audible line, write it as the `melody`.

In four voices `G::7alt` and `G::7#9` sound the same. For the whole altered sound use
`voicing: dense`, or pick the notes you want with `Ab::minadd6/G` or `Db::7/G`.

## Sus

`D::min7/G` (9sus4) and `F::maj7/G` (13sus4) put the predominant over the dominant's root.
They can resolve, `D::min7/G, G::7b9, C::maj9`, or simply be where the music lives, shifting in
parallel: `D::min7/G, F::min7/Bb, Ab::min7/Db`.

## Further out

- **Coltrane's cycle,** three homes a major third apart, each with its dominant:
  `C::maj7, Eb::7, Ab::maj7, B::7, E::maj7, G::7, C::maj7`.
- **Modal:** one chord for a long time, `D::min11*8, Eb::min11*8`. What changes is the line.
- **Upper structures:** a plain triad over a dominant's bass. The slash takes one bass note, so
  `Eb::maj/G` loses the third and seventh underneath. Use the named altered chords.
- **Blues:** I, IV and V are all sevenths and none has to resolve: `C::7, F::7, C::7, G::7`.
  `C::7split3` has both thirds.
