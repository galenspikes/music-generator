// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The saved-progression library, stored on-device in localStorage.
//
// The library belongs on the device, the way a hardware synth remembers its own
// patches: it survives restarts and redeploys, works offline, and needs no
// engine call. (The engine's server-side progression store was unused and has
// been removed.)
//
// The functions return Promises so this stays a drop-in replacement for the
// previous fetch-based API (callers already `.then()` them).
const KEY = "chords_library_v1";

function readAll() {
  try {
    const raw = localStorage.getItem(KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function writeAll(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    throw new Error("This browser's storage is full or turned off.");
  }
}

// A progression's name is its id: made from the first title it was saved under,
// and its own whatever other titles look like ("Vamp #1" and "Vamp 1").
function freeName(list, title) {
  const slug =
    title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "untitled";
  const taken = new Set(list.map((p) => p.name));
  let name = slug;
  for (let n = 2; taken.has(name); n++) name = `${slug}-${n}`;
  return name;
}

/** Another progression has this title: `name` is which. */
export class TitleTakenError extends Error {
  constructor(title, name) {
    super(`You already have “${title}”.`);
    this.name = "TitleTakenError";
    this.taken = name;
  }
}

export function listProgressions() {
  return Promise.resolve(readAll());
}

export function loadProgression(name) {
  const found = readAll().find((p) => p.name === name);
  return found ? Promise.resolve(found) : Promise.reject(new Error(`Progression '${name}' not found`));
}

/** Save over the progression `name`, or as a new one if it's null. If another
 *  has the title already that's a TitleTakenError, unless `replace` names it (this
 *  one takes its place) or `copy` is set. Rejects if it can't be stored. */
export async function saveProgression(
  name, { keys, modes, title, tags = [], tempo = null }, { replace = null, copy = false } = {}
) {
  const list = readAll();
  const other = copy ? null : list.find((p) => p.title === title && p.name !== name);
  if (other && other.name !== replace) throw new TitleTakenError(title, other.name);
  const id = name || other?.name || freeName(list, title);
  const entry = { name: id, title, tags, keys, modes, tempo, saved: new Date().toISOString() };
  writeAll([...list.filter((p) => p.name !== id && p !== other), entry]);
  return entry;
}

export async function deleteProgression(name) {
  writeAll(readAll().filter((p) => p.name !== name));
  return { ok: true };
}

// Whether a progression is still in the library.
export function nameExists(name) {
  return readAll().some((p) => p.name === name);
}
