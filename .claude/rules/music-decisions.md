# Musical decisions are the user's

Bring these as options and wait for the choice. Don't settle them in code:

- **Anything that changes how an existing song, preset or groove sounds, bug fixes
  included.** Give a before and after to hear first (the `hear-change` skill).
- **The user's last yes to a song or a sound is given in the web instrument,** where everyone
  else hears it. The pages `hear-change` makes are for sketches: they use FluidSynth and
  a SoundFont the site doesn't have. Say which of the two the user is listening to.
- **Default and preset values:** the home sound (`musicgen/ground.py`), the feels (`tight`,
  `laidback`, `swing`, `funk`), the starter patches, how strong an effect is by default.
- **Songs and grooves** in `songs/` and `library/`: don't add, remove or rewrite
  any unless asked.
- **Chord names and recipes** (`library/chord_recipes.py`): what a name means, which
  notes it has.
- **Voice leading, counterpoint, tonal tension, and how the parts respond to each other.**
  The user shapes these hands-on. Parts responding to each other is parked: don't raise
  it as the next step.

The idea behind the instrument: there is a home (one Cmaj7, straight eighths, e-piano,
120 bpm, held), and music is what you do to leave it and come back. Read
`docs/explanation/stasis-and-function.md` before proposing anything musical.

When you offer options, make them audible and few, say what differs between them in
plain musical words, and say which you'd pick.

Say only what you've checked about a sound. Which instrument plays comes from the MIDI, not
the song file, and "it sounds different there" needs a measured reason before you call it
just the samples.
