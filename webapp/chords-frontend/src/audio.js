// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Client-side soundfont playback via smplr (https://github.com/danigb/smplr) —
// pure Web Audio, no Tone.js/@magenta dependency, so a chord can be struck
// instantly with no backend round-trip. The AudioContext + instrument are
// created lazily on first user gesture (iOS/Chrome autoplay policy).
//
// Strike is a short, auto-releasing hit; Sustain rings until stopped; Arpeggio
// plays each note in turn, once.
//
// The play functions reject if the sounds can't be loaded, with a message to show.
import { Soundfont } from "smplr";

export const INSTRUMENTS = [
  { id: "acoustic_grand_piano", label: "Grand Piano" },
  { id: "electric_piano_1", label: "Electric Piano" },
  { id: "string_ensemble_1", label: "Strings" },
  { id: "choir_aahs", label: "Choir" },
];

const VELOCITY = 92;
const STRIKE_SECONDS = 1.4; // auto-release length for a short "strike"
const ARPEGGIO_NOTE_SECONDS = 0.9;
const ARPEGGIO_GAP_MS = 150;

let ctx = null;
let loaded = null; // { id, ready }: the current instrument, and the promise of its sampler
let turn = 0; // counts plays and stops, so one that had to wait knows it's been overtaken
let activeStops = []; // currently-ringing notes
let timers = []; // scheduled progression and arpeggio steps

function loadInstrument(id) {
  if (loaded?.id !== id) {
    const sampler = Soundfont(ctx, { instrument: id });
    loaded = { id, ready: sampler.ready.then(() => sampler) };
  }
  return loaded.ready;
}

function stopNotes() {
  for (const stop of activeStops) stop();
  activeStops = [];
}

// Full stop: whatever is scheduled, ringing, or still waiting for its sounds.
export function stopAll() {
  turn += 1;
  timers.forEach(clearTimeout);
  timers = [];
  stopNotes();
}

// Stops what's playing and gets the instrument ready. Null if something else
// was played, or Stop pressed, in the meantime: then there's nothing to play.
async function begin(instrumentId) {
  stopAll();
  const mine = turn;
  if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
  try {
    if (ctx.state === "suspended") await ctx.resume();
    const sampler = await loadInstrument(instrumentId);
    return mine === turn ? sampler : null;
  } catch {
    if (loaded?.id === instrumentId) loaded = null; // the next try loads them again
    if (mine !== turn) return null;
    const { label } = INSTRUMENTS.find((i) => i.id === instrumentId);
    throw new Error(`Couldn't load the ${label} sounds. Check your connection and try again.`);
  }
}

function strikeNotes(sampler, midiNotes, durationSec) {
  stopNotes();
  activeStops = midiNotes.map((note) =>
    sampler.start({ note, velocity: VELOCITY, duration: durationSec ?? undefined }));
}

const later = (ms, fn) => timers.push(setTimeout(fn, ms));

// Notes one at a time, ascending, the first one `at` milliseconds from now.
function rollNotes(sampler, midiNotes, at, durationSec) {
  midiNotes.forEach((note, i) =>
    later(at + i * ARPEGGIO_GAP_MS, () => strikeNotes(sampler, [note], durationSec)));
}

// A short, percussive hit — all notes together, auto-releasing.
export async function playChord(midiNotes, instrumentId) {
  const sampler = await begin(instrumentId);
  if (sampler) strikeNotes(sampler, midiNotes, STRIKE_SECONDS);
}

// All notes together, ringing until stopAll() is called.
export async function playSustain(midiNotes, instrumentId) {
  const sampler = await begin(instrumentId);
  if (sampler) strikeNotes(sampler, midiNotes, null);
}

export async function playArpeggio(midiNotes, instrumentId) {
  const sampler = await begin(instrumentId);
  if (sampler) rollNotes(sampler, midiNotes, 0, ARPEGGIO_NOTE_SECONDS);
}

// steps: [{ notes: number[], mode }], each played according to its own
// mode — "strike" plays the chord as a short block hit, "sustain" rings it
// through to the next onset with no early release, and "arpeggio" spreads its
// notes across the step's beat. This is how a chord's own Strike/Sustain/Arp
// mode (set in the builder) carries through into full-progression playback,
// not just its standalone preview.
//
// `loop: true` repeats the whole progression until stopAll() is called —
// scheduled as a self-rescheduling pass (not setInterval) since a pass's
// duration depends on step count/bpm. `onStep(i)` fires at each step's onset
// (drives the HUD monitor); `onEnd()` fires once a non-looping pass finishes.
export async function playProgression(steps, instrumentId, { bpm, loop = false, onStep, onEnd }) {
  const sampler = await begin(instrumentId);
  if (!sampler) return;
  const beatMs = (60 / bpm) * 1000 * 2; // two beats per step
  const beat = beatMs / 1000;

  const schedulePass = () => {
    steps.forEach(({ notes, mode }, i) => {
      const at = i * beatMs;
      later(at, () => onStep(i));
      if (mode === "arpeggio") rollNotes(sampler, notes, at, Math.min(ARPEGGIO_NOTE_SECONDS, beat));
      else later(at, () => strikeNotes(sampler, notes, mode === "sustain" ? null : beat * 0.9));
    });
    later(steps.length * beatMs, loop ? schedulePass : onEnd);
  };
  schedulePass();
}
