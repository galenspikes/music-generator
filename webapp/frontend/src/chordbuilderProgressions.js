// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// ChordBuilder kept the progressions people saved in this browser's localStorage
// (chords_library_v1, on the same address as the instrument). The instrument
// copies each one into its library once, as a preset: its chords, its tempo and
// its title, with its tags in the description and everything else at home.
// ChordBuilder's own entries stay where they are; nothing here deletes them.
// How each chord played in ChordBuilder (strike, sustain, arpeggio) doesn't come
// along: in the instrument the rack decides that.
import { isTitleTaken, savePresetAsTitled } from "@shared/backend.js";

const SAVED = "chords_library_v1";
const COPIED = "mg_progressions_copied"; // the names of the ones copied already

function readList(key) {
  try {
    const list = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

/** A progression as a preset: { title, spec, description }. */
export function presetFor({ title, keys, tempo, tags }) {
  const tagged = Array.isArray(tags) && tags.length ? ` Tags: ${tags.join(", ")}.` : "";
  return {
    title: (title || "").trim() || "Untitled progression",
    spec: { keys: keys.trim(), ...(tempo ? { bpm: tempo } : {}) },
    description: `From ChordBuilder.${tagged}`,
  };
}

/** Save under the progression's title, or, if a preset has it already,
 *  "Title (ChordBuilder)", then "Title (ChordBuilder 2)" and on. Never over
 *  anything. */
async function saveBeside(preset) {
  for (let n = 1; ; n++) {
    const title = n === 1 ? preset.title : `${preset.title} (ChordBuilder${n === 2 ? "" : ` ${n - 1}`})`;
    try {
      return await savePresetAsTitled({ ...preset, title });
    } catch (e) {
      if (!isTitleTaken(e) || n >= 100) throw e;
    }
  }
}

async function copyWaiting() {
  const copied = new Set(readList(COPIED));
  const waiting = readList(SAVED).filter((p) => p && typeof p.name === "string" && !copied.has(p.name));
  let done = 0;
  let error = null;
  for (const p of waiting) {
    if (typeof p.keys === "string" && p.keys.trim()) {
      try {
        await saveBeside(presetFor(p));
        done += 1;
      } catch (e) {
        error = e.message;
        break; // the rest wait for the next time
      }
    }
    copied.add(p.name); // also one with no chords: there's nothing to copy
  }
  try {
    localStorage.setItem(COPIED, JSON.stringify([...copied]));
  } catch {
    /* with storage turned off there was nothing saved to copy either */
  }
  return { done, error };
}

/** Copy every progression saved in ChordBuilder that hasn't been copied yet.
 *  Resolves to { done, error }: how many came over, and why the rest didn't. One
 *  tab at a time, so two open tabs don't copy the same one twice. */
export function copyProgressions() {
  return navigator.locks ? navigator.locks.request("mg-copy-progressions", copyWaiting) : copyWaiting();
}
