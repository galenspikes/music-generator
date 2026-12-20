---
name: write-music
description: Write chords, drum grooves, melodies or whole songs in this project's token language, as two or three short sketches to choose from. Use when asked to write, sketch, arrange or transcribe music, or to make a groove, progression or song file.
argument-hint: "[what to write]"
---

# Write music

Brief: $ARGUMENTS

**For a whole song, settle the brief first,** in one round of questions, and play it back in
a few lines: the shape over time; what pulls it away from home (harmony, rhythm, the voices,
the sound) and in which order; how long; what the far point is like; how it ends. Ask for the
user's own ideas before offering yours. What's settled is in `.claude/queue.md`.

1. **Read the language first;** don't write tokens from memory.
   - `docs/reference/token-grammar.md`: chords, drums, melody
   - `docs/reference/song-format.md`: song files
   - `library/chord_recipes.py`: the chord names that exist
   - the `harmony`, `voice-leading` and `post-tonal` skills, for the idiom asked for and what
     four voices make of it
   - `docs/explanation/stasis-and-function.md`: what the music is for
   - `docs/tutorials/02-your-first-song.md`, for how the pieces of a song fit
2. **Sketch two or three, 8 to 20 seconds each,** that differ in something you can hear:
   the harmony, the groove, how far it strays from home. Not one idea in three keys.
3. **Put them on one page** with `hear-change`, without `--before`. Say in a line each what
   the idea is, and which you'd pick. Wait for the choice.
4. **Build out the pick** as a song file in the scratchpad, and play it to the user the
   same way. It goes in `songs/` or `library/` only if they ask, and after they've heard it
   in the web instrument (`./start-webapp`).

## Easy to get wrong

- Quality needs the colons: `C::maj7`. A bare `C` gets its quality from the chord families.
  Minor is `A::min7`.
- The number in the middle is the inversion: `C:1:maj7`. Slash bass needs the colons too:
  `G::maj/C`.
- There is no `7sus4`; it's `sus4add7`. A wrong name is an error that suggests the nearest.
- Drums are a duration and then letters: `ebg` is an eighth with kick and closed hat, and
  `sc` is a sixteenth snare. Count the beats: a 4/4 bar adds up to 4.
- Melodies are separated by spaces, and the comma means an octave down: `q1 e2 e3 h5,`.
- For one chord held as written, use `vamp`.
- For a groove, length is `seconds`; in a song file it's `bars` or `repeat`.
- In a song, `voicing: dense` switches off `satb` and `bass`.
- `voices` beats `instrument`, also when it's only in `defaults`: a section's `instrument: 44`
  is then silently ignored. Set the section's `voices`, and check the programs in the MIDI.

Transcribing a real song: check the key, form and changes against a chart the user gives
you, and say which parts you're unsure of.
