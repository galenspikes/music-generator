// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What ChordBuilder plays, through the instrument's synth and SoundFont
// (webapp/shared/sound/). Everything is written as a short MIDI take and rendered,
// so nothing here makes a sound of its own.
//
// The play functions settle when the sound starts, or when something else is played
// or Stop pressed first. They reject if it can't play, with a message to show.
import { writeMidi } from "@shared/sound/midi.js";
import "@shared/sound/song-player.js";
import { DEFAULT_FONT, onFont, soundsAt, useFont } from "@shared/sound/sound.js";

export const INSTRUMENTS = [ // `program`: General MIDI, counted from 0
  { id: "acoustic_grand_piano", label: "Grand Piano", program: 0 },
  { id: "electric_piano_1", label: "Electric Piano", program: 4 },
  { id: "string_ensemble_1", label: "Strings", program: 48 },
  { id: "choir_aahs", label: "Choir", program: 52 },
];

const VELOCITY = 92;
const STRIKE_SECONDS = 1.4;
const SUSTAIN_SECONDS = 120; // until stopped, or this long
const ARPEGGIO_NOTE_SECONDS = 0.9; // the last one; the others stop at the next
const ARPEGGIO_GAP_SECONDS = 0.15;

// The instrument's build has the files.
soundsAt(import.meta.env.MODE === "browser" ? "../app/sound/" : "../sound/");
useFont(DEFAULT_FONT);

const player = document.createElement("song-player");
player.hidden = true;
document.body.append(player);

let waiting = null; // { resolve, reject } of the play that hasn't started yet
let steps = null; // { seconds, count, onStep, onEnd } of the progression that plays
let font = {};

onFont((status) => {
  font = status;
  if (status.state === "failed")
    waiting?.reject(new Error("Couldn't load the sounds. Check your connection and try again."));
});
player.addEventListener("error", () => waiting?.reject(new Error("This didn't play. Try again.")));
player.addEventListener("start", () => { waiting?.resolve(); showStep(-1); });

function showStep(last) {
  if (!steps) return;
  const { seconds, count, onStep, onEnd } = steps;
  const step = Math.floor(player.currentTime / seconds);
  if (!player.playing || step >= count) { steps = null; onEnd(); return; }
  if (step !== last) onStep(step);
  requestAnimationFrame(() => showStep(step));
}

/** Full stop: what's playing, and what waits for its sounds. */
export function stopAll() {
  steps = null;
  player.stop();
  waiting?.resolve();
  waiting = null;
}

function play(notes, instrumentId, loop = 0) {
  stopAll();
  if (font.state === "failed") useFont(DEFAULT_FONT);
  const { program } = INSTRUMENTS.find((i) => i.id === instrumentId);
  return new Promise((resolve, reject) => {
    waiting = { resolve, reject };
    player.loop = loop;
    player.load(writeMidi(notes, { program, velocity: VELOCITY }));
    player.startWhenReady();
  });
}

const together = (pitches, start, seconds) => pitches.map((pitch) => ({ pitch, start, end: start + seconds }));

// One at a time, ascending, none of them past `until`.
const rolled = (pitches, start, until = Infinity) => pitches.map((pitch, i) => {
  const at = start + i * ARPEGGIO_GAP_SECONDS;
  const length = i < pitches.length - 1 ? ARPEGGIO_GAP_SECONDS : ARPEGGIO_NOTE_SECONDS;
  return { pitch, start: at, end: Math.min(at + length, until) };
}).filter(({ start: at, end }) => end > at);

/** A short hit, all notes together. */
export const playChord = (pitches, instrumentId) =>
  play(together(pitches, 0, STRIKE_SECONDS), instrumentId);

/** All notes together, held until stopAll(). */
export const playSustain = (pitches, instrumentId) =>
  play(together(pitches, 0, SUSTAIN_SECONDS), instrumentId);

/** Each note in turn, once. */
export const playArpeggio = (pitches, instrumentId) => play(rolled(pitches, 0), instrumentId);

/** One step after another: [{ notes, mode }]. A "strike" is a short hit, "sustain"
 *  lasts until the next step, and "arpeggio" rolls the notes. With `loop` it starts
 *  over until stopAll(). `onStep(i)` says where it is; `onEnd()` that it's done. */
export function playProgression(chords, instrumentId, { bpm, loop = false, onStep, onEnd }) {
  const seconds = 2 * (60 / bpm); // two beats per step
  const notes = chords.flatMap(({ notes: pitches, mode }, i) => {
    const start = i * seconds;
    if (mode === "arpeggio") return rolled(pitches, start, start + seconds);
    return together(pitches, start, mode === "sustain" ? seconds : seconds * 0.9);
  });
  const playing = play(notes, instrumentId, loop ? chords.length * seconds : 0);
  steps = { seconds, count: chords.length, onStep, onEnd };
  return playing;
}
