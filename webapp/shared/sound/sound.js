// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Everything a page plays goes through here: one synth (synth-worker.js), one
// SoundFont at a time, one audio context.

import settings from "./settings.json";

export const RATE = settings["synth.sample-rate"];

// Where the instrument's build has the worker and the SoundFont, from this page.
let folder = "sound/";
/** For the pages next to the instrument: they share its files, so they download once. */
export const soundsAt = (path) => { folder = path; };

/** The SoundFont everyone starts with. build_sound.py puts it next to the worker. Its size,
 *  in bytes, is for "loading sounds 40%": GitHub Pages sends it gzipped, and then says only
 *  the gzipped length. sound.py pins the file, and a browser test checks the size. */
export const DEFAULT_FONT = { id: "default", label: "MuseScore General", size: 39_900_972,
                              get path() { return `${folder}MuseScore_General.sf3`; } };

let worker = null;
let context = null;
let loading = null; // the font being loaded, or loaded
let nextPlayer = 1;
const players = new Map(); // id → what it does with its audio
const fontListeners = new Set();

/** { font, state: "loading" | "ready" | "failed", size, total, error } */
let fontStatus = { state: "loading", font: null, size: 0, total: 0 };
const report = (status) => {
  fontStatus = { ...fontStatus, ...status };
  fontListeners.forEach((listen) => listen(fontStatus));
};

function start() {
  worker = new Worker(new URL(`${folder}synth-worker.js`, document.baseURI));
  worker.onmessage = ({ data }) => {
    if (data.type.startsWith("font-")) {
      if (data.id !== loading.id) return; // another one was picked meanwhile
      if (data.type === "font-progress") report({ size: data.size, total: data.total });
      else if (data.type === "font-ready") report({ state: "ready" });
      else report({ state: "failed", error: data.error });
    } else players.get(data.player)?.(data);
  };
  worker.onerror = (e) => { e.preventDefault(); report({ state: "failed", error: e.message || "no synth" }); };
}

/** Play everything with `font`: { id, label } and a `path` on this site (and its `size`, if
 *  known) or a `file`. */
export function useFont(font) {
  if (!worker || fontStatus.state === "failed") { worker?.terminate(); start(); }
  loading = { id: Symbol.for(`${font.id}:${performance.now()}`).description, font };
  report({ state: "loading", font, size: 0, total: 0, error: "" });
  worker.postMessage({ type: "font", id: loading.id, file: font.file, size: font.size,
                       url: font.path && new URL(font.path, document.baseURI).href });
}

/** Call `listen` with the font's status, now and whenever it changes. */
export function onFont(listen) {
  fontListeners.add(listen);
  listen(fontStatus);
  return () => fontListeners.delete(listen);
}

/** What to show while the sounds load: "loading sounds 40%". */
export const loadingText = ({ size, total }) =>
  (size && total ? `loading sounds ${Math.round(100 * size / total)}%` : "loading sounds…");

/** The page's audio output. At the synth's own rate, so nothing is resampled. */
export function audio() {
  // An iPhone's silent switch mutes a page's sound unless it says it's playing music.
  if (!context && navigator.audioSession) navigator.audioSession.type = "playback";
  context ||= new AudioContext({ sampleRate: RATE });
  return context;
}

/** Browsers keep audio off until a click or a key. */
export const unlock = () => { if (audio().state === "suspended") audio().resume().catch(() => {}); };

/** Something that renders takes. `render(midi)` starts a new one and drops the
 *  one before; `onAudio({ samples })` gets it piece by piece (16-bit, left and right in
 *  turn), then `onEnd()`. */
export function newVoice({ onAudio, onEnd, onError }) {
  const player = nextPlayer++;
  let take = 0;
  players.set(player, (data) => {
    if (data.take !== take) return;
    if (data.type === "audio") onAudio(data);
    else if (data.type === "rendered") onEnd();
    else onError(data.error);
  });
  return {
    render: (midi) => worker.postMessage({ type: "render", player, take: ++take, midi }),
    drop: () => { take += 1; },
  };
}
