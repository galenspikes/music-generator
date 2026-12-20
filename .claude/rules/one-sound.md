# It sounds the same everywhere

What the user hears while we work on it, what the web instrument plays, and what comes out
as audio are the same sound: the same notes, instruments, balance, stereo, room and note
lengths. Otherwise approving something by ear means nothing.

- **One synth, one default SoundFont.** Sketch pages, the instrument, ChordBuilder, the home
  page and `./play_music` all use FluidSynth with MuseScore General, at the same settings.
  Someone can pick another SoundFont; then everything in that place uses it.
- **Never add another way of making sound,** and never approximate one with another. If a
  place can't use the shared one yet, say so on the spot and in the queue.
- **A test compares them.** The same song from the browser and from a render must match,
  measured on the audio: the level of each part, left and right, and how long notes last.
- **A MIDI file is the exception.** It holds the notes and the mix, but whatever opens it
  brings its own sounds. Say so where one is exported.

`sound.py` and `webapp/shared/sound/settings.json` have the one definition; the browser test
"./play_music renders what the instrument plays" compares the two. Not true yet everywhere:
what still differs is in `.claude/queue.md`.
