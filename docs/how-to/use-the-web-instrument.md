# How to use the web instrument

*Goal: make music in the browser — no install, no music theory required. Turn a
knob or edit a chord, press ▶, and hear what you changed.*

Open the hosted instrument: **<https://galenspikes.github.io/music-generator/app/>**
(the landing page at <https://galenspikes.github.io/music-generator/> links to it too).
The music engine runs inside your browser, so there's nothing to install and
nothing is sent to a server. The first visit takes a few seconds to load the
engine and the sounds (about 55 MB, then cached). It opens with one chord, held:
press **▶** on the player and you're off.

Presets and songs you save are kept in this browser, on this device. To move
your settings to another device, use **Export** and **Import**.

## The five tabs

Across the top: **Listen · Library · Song · Editor · Docs.**

- **Listen** — the player, a piano-roll of what's playing, and quick chord presets.
  This is where you *hear* the current patch.
- **Library** — **your saved songs and presets**. Clicking one loads it and jumps back to Listen.
  Progressions you saved in ChordBuilder, when it was an app of its own, are here too, as
  presets: the instrument copies each one from the same browser once, with its chords, tempo
  and title, and its tags in the description.
- **Song** — the piece as a song: a title, a tempo, defaults (key, mode, instrument,
  voicing, chord length) and a list of sections, each with its own chords, melody and
  groove. **+ Add section** adds one. **▸ Generate & Play** makes a take of the song and
  plays it; **Save** keeps it in the Library. With no song loaded, it starts a new one: a
  single section on a starter chart.
- **Editor** — every control, grouped into modules (Harmony, Voicing, Bass,
  Percussion, …). This is where you *shape* the sound.
- **Docs** — this documentation, in-app.

## The transport (top bar)

- **BPM** — tempo. Drag right for faster.
- **SoundFont** — the sounds it plays with. It starts with *MuseScore General*. Choose
  **Open a SoundFont…** to play through an `.sf2` or `.sf3` file of your own. The file stays
  on your computer and in this browser, and nothing is uploaded; **×** removes it. If you run
  the instrument yourself, the files in `SoundFonts/` are in the list too.
- **⚄ new take** — keeps all your settings but rerolls the random seed, so you get
  a fresh variation of the same idea. Great for "almost — give me another."
- The little lamp shows status: **generating** (with a live timer) → **ready**.

## What each knob does (and what to listen for)

You don't need to know them all. Every control has a **?** bubble — hover (or tap on
mobile) for a one-line explanation. The ones worth reaching for first:

- **Harmony › keys** — the chord progression itself, e.g.
  `C::maj7, A::min9, D::min7, G::13`. This is the heart of the piece. The chord
  presets on the Listen tab give you starting points; the
  [chord grammar](write-chord-progressions.md) explains the syntax. Or press **build**
  and edit it as cards: tap a root, a quality, an inversion or a bass note, set how many
  times each repeats, gather chords into a repeating group, and press ▸ on a card to
  hear it with the patch's instrument and voicing. The dice rerolls a card, a group or
  every chord once you open its lock. This was ChordBuilder: the home page's **Just chords**
  opens the instrument here, and so does the old ChordBuilder address.
- **Voicing › voicing** — *SATB* is clean four-part harmony; **switch to *dense*** and
  every chord tone sounds across the register — instantly lusher and more complex.
- **Voicing › satb-style** — *block* re-voices a fresh chord on every hit; **switch to
  *counterpoint*** and the voices break into flowing, independent lines.
- **Voicing › counterpoint-step** — with counterpoint on, **lower this** (e.g. 0.25)
  for faster, busier lines; raise it for calmer motion.
- **Percussion › perc fill rate** — **0 is a locked, repeating groove;** turn it up and
  the drums keep swapping in fills. At 1 they never sit still.
- **Bass › bass-style** — *follow* hugs the harmony; try *walking* for a jazz feel, or
  set it to *none* to hear the harmony bare.
- **Dynamics › swing** — nudge off 0 for a swung, human feel.

Change anything and a new take is ready in a moment; press **▶** to hear it. The fastest
way to learn a knob is to move it and listen.

## Save and export your creation

- **Save** (top of the page) stores the current settings as a named **preset** — it
  shows up under *Library › Presets*. Tick **"use as my home preset"** and the app
  will boot straight into it next time.
- **⤓ MIDI** (under the player on the Listen tab) downloads the current piece as a
  standard `.mid` file — drop it into any DAW (Logic, Ableton, GarageBand,
  MuseScore…) to keep composing with real instruments.
- Saving under a name you've already used asks before replacing what's there, and
  loading something else asks first if you have changes that aren't saved.
- Presets live in this browser; MIDI is the portable, shareable artifact.

## From exploring to composing

The instrument opens at home: one held Cmaj7 and nothing else (see
[Stasis and function](../explanation/stasis-and-function.md)). **+ New** starts from a
groove instead, and **⌂ Home** brings every control back home.

1. Change the **keys** to your own progression.
2. Move one thing at a time away from home: the **voicing**, the **percussion**, the
   **tempo**. Use **⚄ new take** when you're close but not quite there.
3. **Save** it as a preset. **⤓ WAV** gives you exactly what you hear. **⤓ MIDI** gives
   you the notes and the mix to finish in your DAW, which plays them with its own sounds.

## Troubleshooting

- **It's silent.** Press **▶** on the player: nothing plays until you do, and after a
  change the new take waits for **▶** too. If you opened a **SoundFont** of your own,
  does it have the instrument you chose?
- **An error popped up.** The toast tells you what's wrong (e.g. an unrecognized
  chord); click **Details** for the raw message. Fix the flagged field, then press **▶**.
- **A control is greyed out.** It can't change what's playing. Some only apply in
  context: *counterpoint-step* only matters when *satb-style* is *counterpoint* or
  *arpeggio*, and *bass-step* is ignored when *bass-style* is *follow*. Hold the pointer
  over it to see what it's waiting for. You can still change it, ready for when it applies.
- **A control is greyed out and won't move.** A song is loaded. It brings its own chords
  and section lengths, so controls like *keys*, *seconds* and *random-roots* don't apply
  to it. Press **+ New** to start a groove, where they all do.
- **A control changed only part of a song.** Your change replaces the song's overall
  setting. A section that states its own (its own bass style, say) keeps it. *No perc*
  is the exception: it silences every section.

## Run it locally (developers)

From a checkout, with Node and Python 3 installed, `./start-webapp` builds the app and
serves it at http://localhost:8753/app/ exactly as the public site runs it, with the home
page at `/`. `./stop-webapp` stops it. After an edit, run
`./start-webapp` again (it rebuilds what changed, in about 2 seconds) and reload the page.

**How it's wired:** the backend is a thin FastAPI layer over `musicgen/web/generator_api.py` (the
in-process seam — generation happens in memory and returns MIDI plus stem info); the
frontend's control surface is generated from the engine's own parameter schema, so it
always reflects the full feature set. The chord and percussion token editors write the
same tokens documented in the [token grammar](../reference/token-grammar.md).

## See also
[Write chord progressions](write-chord-progressions.md) ·
[Build percussion patterns](build-percussion-patterns.md) ·
[webapp/README.md](https://github.com/galenspikes/music-generator/blob/main/webapp/README.md) ·
[architecture — web instrument](../explanation/architecture.md)
