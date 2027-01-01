// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// FluidSynth in a worker: the synth `music_generator.py --wav` renders with, so a song sounds
// the same here. A classic worker, copied as it is by build_sound.py, because
// libfluidsynth can't be imported or bundled.
/* global importScripts, Module, FS */
const started = new Promise((resolve) => {
  self.Module = {
    onRuntimeInitialized: resolve,
    // It mentions every file function this build leaves out. They aren't missed.
    printErr: (line) => { if (!line.includes("is a stub")) console.warn(line); },
  };
});
importScripts("libfluidsynth.js");
const settingsFile = fetch("settings.json").then((answer) => answer.json());

const CHUNK = 64 * 1378; // two seconds, in the blocks of 64 it works in
const FIRST = 64 * 172; // the first one is a quarter of a second, to be heard sooner
const TAIL = 2; // at most this many chunks after the last note, for the room to fade
const FONT = "/font";
const PLAYING = 1; // FLUID_PLAYER_PLAYING

let sound = null; // settings.json: what every synth here and in sound.py is set to
let synth = null; // { synth, settings }, with the SoundFont in it
const newest = new Map(); // the last take each player asked for
let queue = Promise.resolve(); // there is one synth: one thing at a time

const pause = () => new Promise((resolve) => setTimeout(resolve)); // lets messages in

// `caches` is missing on plain-http pages (WebKit, or any device on a LAN address): then
// nothing is kept, and the font downloads each visit.
const keptFonts = async () => globalThis.caches?.open("soundfonts").catch(() => null);

/** A file from the site, of `total` bytes if that's known. Reports how much is in. */
async function download(url, id, total) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`HTTP ${answer.status}`);
  // What it counts is the file as it unpacks. A server that compresses it gives the
  // compressed length, which the count passes before the end.
  if (!total && !answer.headers.has("content-encoding")) total = Number(answer.headers.get("content-length")) || 0;
  const parts = [];
  let size = 0;
  for (const reader = answer.body.getReader(); ;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    size += value.length;
    postMessage({ type: "font-progress", id, size, total });
  }
  return new Blob(parts);
}

const call = (name, types, ...args) => Module.ccall(name, "number", types, args);

function close({ synth: it, settings }) {
  call("delete_fluid_synth", ["number"], it);
  call("delete_fluid_settings", ["number"], settings);
}

/** A synth as sound.py starts one, playing the SoundFont in FONT. */
function open() {
  const settings = call("new_fluid_settings", []);
  const faster = {
    "synth.dynamic-sample-loading": 1, // load only the instruments that play
    "player.reset-synth": 0, // and keep them after the last note, for the next take
  };
  for (const [name, value] of Object.entries({ ...sound, ...faster })) {
    const kind = ["num", "int", "str"][call("fluid_settings_get_type", ["number", "string"], settings, name)];
    // It has one reverb, the one settings.json names for newer versions, and no setting for it.
    if (!kind) continue;
    call(`fluid_settings_set${kind}`, ["number", "string", typeof value], settings, name, value);
  }
  const it = { settings, synth: call("new_fluid_synth", ["number"], settings) };
  if (call("fluid_synth_sfload", ["number", "string", "number"], it.synth, FONT, 1) >= 0) return it;
  close(it);
  throw new Error("this isn't a SoundFont it can read");
}

async function loadFont({ id, url, file, size }) {
  await started;
  sound = await settingsFile;
  const kept = file || await (await (await keptFonts())?.match(url))?.blob();
  const font = kept || await download(url, id, size);
  const bytes = await font.arrayBuffer();
  if (synth) close(synth);
  synth = null;
  FS.writeFile(FONT, new Uint8Array(bytes), { canOwn: true });
  synth = open();
  postMessage({ type: "font-ready", id });
  // For the next visit. If there's no room, it downloads again.
  if (!kept) keptFonts().then((cache) => cache?.put(url, new Response(font))).catch(() => {});
}

async function render({ player, take, midi }) {
  const isNewest = () => newest.get(player) === take;
  if (!synth || !isNewest()) return;
  // A new synth for every take, so nothing of the last one is heard in it. The old
  // one goes once this one has begun, which keeps the instruments they share loaded.
  let last = synth;
  synth = open();
  const song = call("new_fluid_player", ["number"], synth.synth);
  // On the heap: an "array" goes on the stack, which a take of more than a few minutes
  // overflows, and then nothing plays until the page loads again.
  const bytes = new Uint8Array(midi);
  const file = call("malloc", ["number"], bytes.length);
  Module.HEAPU8.set(bytes, file);
  call("fluid_player_add_mem", ["number", "number", "number"], song, file, bytes.length);
  call("free", ["number"], file); // the player keeps its own copy
  call("fluid_player_play", ["number"], song);
  // Kept 16-bit, left and right in turn, as a WAV file holds them: half what floats take,
  // so a take of an hour or more fits in a page. Rounded, with no dither: silence stays silent.
  const out = call("malloc", ["number"], CHUNK * 8);
  for (let tail = 0, size = FIRST; isNewest() && tail < TAIL; await pause(), size = CHUNK) {
    if (call("fluid_player_get_status", ["number"], song) !== PLAYING) tail += 1;
    call("fluid_synth_write_float", Array(8).fill("number"), synth.synth, size, out, 0, 2, out, 1, 2);
    if (last) close(last);
    last = null;
    const floats = new Float32Array(Module.HEAPU8.buffer, out, size * 2);
    const samples = new Int16Array(size * 2);
    for (let i = 0; i < samples.length; i++) {
      samples[i] = Math.round(Math.max(-1, Math.min(1, floats[i])) * 32767);
    }
    postMessage({ type: "audio", player, take, samples }, [samples.buffer]);
  }
  call("free", ["number"], out);
  call("delete_fluid_player", ["number"], song);
  if (isNewest()) postMessage({ type: "rendered", player, take });
}

self.onmessage = ({ data }) => {
  if (data.type === "font") {
    queue = queue.then(() => loadFont(data))
      .catch((e) => postMessage({ type: "font-failed", id: data.id, error: String(e.message || e) }));
  } else {
    newest.set(data.player, data.take);
    queue = queue.then(() => render(data))
      .catch((e) => postMessage({ type: "render-failed", player: data.player, take: data.take,
                                  error: String(e.message || e) }));
  }
};
