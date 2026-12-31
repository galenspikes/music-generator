---
description: The exact rules of the written notation for chords, drums and melody. What each token means, and how tokens combine and repeat.
---

# Token grammar reference

The single source of truth for the mini-languages used on the command line.
Behavior here is pinned by `tests/test_chord_tokens.py` (chord tokens),
`tests/test_percussion_tokens.py` (percussion tokens), `tests/test_melody.py`
(melody tokens) and `tests/test_operators.py` (the operators they share).

There are three token languages: **chord tokens** (used by `--keys`),
**percussion tokens** (used by `--perc-main`, `--perc-interrupters`,
`--chord-interrupters`) and **melody tokens** (a song's `melody`). All three share
the [operators](#3-operators-repeat-group-fit): repeat, group and fit.

---

## 1. Chord tokens (`--keys`)

`--keys` is honored by default: the comma-separated list **is** the
progression, cycled to fill `--seconds`. This is where the token grammar below
applies.

Two flags change how roots are chosen instead:

- `--random-roots` → `--keys` is **ignored**; the engine shuffles a
  circle-of-fifths default and chooses chord qualities from `--chords`.
- `--full-progression` → plays the roots through once and stops, whatever
  `--seconds` says.

With no `--keys` at all, the engine holds the home chord (`C::maj7`, see
`musicgen/ground.py`).

### 1a. Bare roots
A plain note name, optionally minor. The chord comes from `--chords`/`--chords-order`,
chosen again each time the progression comes round (in songs too).
- `C`, `G`, `Bb`, `F#`
- A minor marker (`m`/`min`) makes it a minor root: the families draw their minor
  chords (`triads` plays A minor for `Am`, `sevenths` Am7 or Am(maj7)). Quartal, sus, add6
  and lyd-dom have no minor chords, so for them `Am` plays as `A`. An uppercase `M` is no
  minor marker: `F#M` is `F#`.
- Sharps are normalized to flats: `C#` → `Db`, `F#m` → `Gbm`, `Ebmin` → `Ebm`.

### 1b. Colon tokens — `root[:inversion][:recipe][/bass]`
Full control over a single chord's quality, inversion, and bass.

| Part | Meaning | Default |
|------|---------|---------|
| `root` | note name, e.g. `C`, `Eb`, `F#`, `Am` | required |
| `inversion` | integer; bass = the Nth recipe tone (mod len) | none (root position) |
| `recipe` | a chord-recipe name (see `library/chord_recipes.py`) | `min` if root ends in `m`, else `maj` |
| `/bass` | explicit bass pitch class — **any** note, not just a chord tone | none |

Empty sections are allowed: `A::maj9` (no inversion), `Am::` (minor, default recipe).

Examples:
- `C::maj7` — C major 7
- `Bbm:1:min7` — B♭ minor 7, 1st inversion
- `A::maj9` — A major 9, root position
- `G::maj/C` — G major over a **C pedal** (C is not in the chord)
- `F::7/Eb` — F dominant 7 over E♭ (a slash chord)
- `C:1:maj/G` — explicit `/bass` **overrides** the inversion (bass = G)

Common recipe names: `maj min dim aug 7 maj7 min7 min9 maj9 9 11 13 sus2 sus4
sus4add7 add6 majadd6 maj7add9 min11 quartal` … and many exotic ones. The full
list lives in `library/chord_recipes.py`.

> Slash bass only works **inside a colon token** (`G::maj/C`). A bare `E/A`
> without a colon is not routed to the slash parser.

Chord symbols as a lead sheet writes them (`Dm7`, `G7`, `Cmaj7`, `C/E`) aren't read:
the error says how each is written here (`D::min7`, `G::7`, `C::maj7`, `C::maj/E`), and
chords with spaces but no comma between them are told to take one.

---

## 2. Percussion tokens (`--perc-main`, `--perc-interrupters`, `--chord-interrupters`)

Form: **`<duration><instrument-letters>[modifiers]`**, comma-separated.

### Durations
| Letter | Beats |
|--------|-------|
| `w` | 4.0 (whole) |
| `h` | 2.0 (half) |
| `q` | 1.0 (quarter) |
| `e` | 0.5 (eighth) |
| `s` | 0.25 (sixteenth) |
| `t` | 0.125 (thirty-second) |

### Instruments
One or more letters after the duration play simultaneously. `r` = rest.
- `qb` — quarter-note kick
- `er` — eighth rest
- `ebg` — eighth-note kick **and** closed hi-hat together
- `ebc` — eighth kick + snare

Drum-letter map (from `library/percussion_library.json`):

| | | | | |
|---|---|---|---|---|
| a Acoustic Bass Drum | b Bass Drum 1 | c Acoustic Snare | d Electric Snare | e Side Stick |
| f Hand Clap | g Closed Hat | h Pedal Hat | i Open Hat | j Crash 1 |
| k Ride 1 | l Ride Bell | m Crash 2 | n Ride 2 | o Splash |
| p China | q Low Floor Tom | s Low Tom | t Low-Mid Tom | u Hi-Mid Tom |
| v High Tom | w Tambourine | x Cowbell | y Cabasa | z Maracas |

(For `--chord-interrupters`, the letter is `c` = "play the chord"; `r` = rest.)

### Per-hit modifiers — `[...]` after a letter
Comma-separated inside the brackets:
- `[vel+N]` / `[vel-N]` — velocity offset (before humanization)
- `[probX]` — play with probability X (0–1, clamped)
- `[flamX]` — add a grace hit X beats later (≥0)
- `[to+N]` / `[toN]` — micro-timing nudge, delay-only ("laid back"): pushes
  this hit N beats later within its own slot, clamped to the slot's
  duration. `[to-N]` parses but clamps to 0 at render time — early/ahead-of-
  the-beat nudges aren't supported (they'd need to reach into the previous
  slot). A `flam` on the same hit trails the (possibly delayed) main hit,
  not the slot start.

Example: `qk[vel+10,prob0.5]sh` — a quarter with ride (louder, 50% chance),
low tom, and pedal hat. `qc[to0.03]` — a quarter snare laid back slightly.

---

## 3. Operators: repeat, group, fit

Chord charts, drum patterns, chord rhythms and melodies share one set of operators,
played out before each language reads its tokens.

- **`token*N`**: the token N times. `C::maj7*4`, `qb*8`, `q5*3`.
- **`[a, b, c]`**: a group, its tokens in order. Groups nest, and a token inside keeps
  its own `*N`: `[A:1:maj*2, B::min]*3`.
- **`[a, b, c]*N`**: the group N times. `[C, G]*2` → `C, G, C, G`.
- **`[a, b, c]=d`**: the group fitted to the length `d`, its notes keeping their
  proportions: a tuplet. `d` is one of `w h q e s t`, dotted in a melody (`=q.`).
  - `[e1 e2 e3]=q` is a triplet: three eighths in the time of a quarter.
  - `[eb, eb, eb, eb, eb]=h` is a quintuplet over a half note.
  - `[q1 e2]=q` plays a quarter and an eighth in one beat: two thirds of it, then one.
  - `=` comes before `*N`: `[eb, eb, eb]=q*4` is four beats of triplets.
  - A fitted group can hold another: `[[e1 e2 e3]=q e5]=h`.
  - Chord charts have no durations, so there's no `=` in one.

Inside a group, tokens are separated as the language separates them: by spaces in a
melody (`[e1 e2 e3]=q`), by commas in a drum pattern or chord rhythm (`[eb, eb, eb]=q`).
A drum's own `[vel+5,prob0.5]` comes after its first letter, so it's never read as a
group.

A fitted group's notes land where they belong: 600 beats of triplets end on beat 600,
and a septuplet's notes are within a tick (1/480 of a beat) of exact. Swing leaves them
there, since they're already written uneven; the notes around them swing as before.

A chart takes at most **9999 chords**: a `*N` (or a group) that would go past that is an
error, not a long wait. `C*10000000` is refused.

These let you write long charts compactly, e.g. one pedal chord 32 times over as
`G:1:sus2add6*32`.

A mistake says what's wrong: a group with no `]`, an empty group, or an `=` with no
length or an unknown one (which names the lengths).

---

## 4. Melody tokens (a song's `melody`)

A monophonic line in **scale degrees** (relative to a key+mode), for a section's
`melody:` field in a song file (see [how-to: add a melody](../how-to/create-an-arrangement.md#add-a-melody)).
Whitespace-separated; `|` barlines are ignored.

Form: **`<duration>[.] ( [#|b]<1-7>['|,]* | r )`**
- **duration**: `w h q e s t` (as above); trailing `.` = dotted (×1.5).
- **degree**: `1`–`7` in the active key/mode.
- **accidental** (before the degree): `#` / `b` — e.g. `#4`, `b7`.
- **octave marks** (after): `'` up, `,` down (repeatable). *(Note: `,` is the
  octave-down mark, so melodies are space-separated, not comma-separated.)*
- **rest**: `r` (e.g. `qr`).
- the [operators](#3-operators-repeat-group-fit) work here too: `q5*3`,
  `[q1 q2]*2`, and tuplets, `[e1 e2 e3]=q`.

Example: `q1 e2 e3 q5 q3 | h2 q1 qr`

The key/mode is **inferred from the chords** (override with the section's `key` and
`mode`). Degrees resolve either against the section key
(`melody_relative: key`, the default) or anchored to the current chord's root
(`melody_relative: chord`, so a motif fits each chord); see the
[song format](song-format.md). There are no melody flags on the command line.
