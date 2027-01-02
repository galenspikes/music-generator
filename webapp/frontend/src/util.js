// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Small pure helpers shared by the instrument's components.

export const pretty = (name) => name.replace(/_/g, " ");

// Mirrors storage.slugify() in the engine: good enough for a client-side
// preview and for URL-encoding; the engine has final say on the saved filename.
export const slugify = (text) => {
  const s = (text || "").trim().toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-").replace(/-{2,}/g, "-").replace(/^-+|-+$/g, "");
  return s || "untitled";
};

// The reserved preset name the app boots into, if the user has saved one.
export const HOME_PRESET = "home";

/** Whether a spec plays a song, rather than a groove. */
export const isSongSpec = (spec) => !!(spec.song || spec.song_yaml);

// Split a generation error into a short user-facing line and an optional raw
// "Details" body. The backend already returns human-written GenerationError
// text (never a stack trace), so the message stays as-is; details only carries
// the full string when it's long or multi-line, i.e. when there's more to see.
export const friendlyError = (raw) => {
  const text = String(raw || "").trim() || "Something went wrong.";
  // Drop a leading Python exception-type prefix ("ValueError: ", "KeyError: ")
  // from the headline: a musician shouldn't have to read exception classes.
  // The untouched text still goes into "Details" for anyone who wants it.
  const firstLine = text.split("\n")[0].replace(/^[A-Za-z_][\w.]*Error:\s*/, "");
  const truncated = firstLine.length > 160;
  const message = truncated ? firstLine.slice(0, 157) + "…" : firstLine;
  const hasMore = truncated || text.includes("\n") || firstLine !== text;
  return { message, details: hasMore ? text : "" };
};

export const matchesFilter = (query, ...fields) => {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return fields.some((f) => (f || "").toLowerCase().includes(q));
};

/** An object URL for base64-encoded MIDI (the shape /api/generate returns). */
export const midiObjectUrl = (base64) => {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes], { type: "audio/midi" }));
};

/** Save a URL's target as a file, the way a download link does. */
export const downloadAs = (url, filename) => {
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
};

/** For a field that holds the instrument's own languages (chords, drums, melodies, names
 *  of sounds): a phone's keyboard must not capitalize or "correct" what's typed. */
export const AS_TYPED = { spellCheck: false, autoCapitalize: "off", autoCorrect: "off" };
