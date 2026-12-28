// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Every call the instrument makes to the engine (/api/...), answered in the page
// by the in-browser engine (webapp/shared/browser-engine/). Nothing else names
// an /api/ address.

/** Parse a JSON response, or throw with the engine's error detail. */
async function json(res) {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = body.detail;
    const err = new Error((detail && typeof detail === "object" ? detail.message : detail)
      || `HTTP ${res.status}`);
    // Generation errors come structured ({error_type, message, suggestion,
    // code}); keep them for an actionable message.
    if (detail && typeof detail === "object") err.structured = detail;
    throw err;
  }
  return res.json();
}

const getJson = (url) => fetch(url).then(json);

const send = (method, url, payload) => fetch(url, {
  method,
  headers: { "content-type": "application/json" },
  body: payload === undefined ? undefined : JSON.stringify(payload),
}).then(json);

const postJson = (url, payload) => send("POST", url, payload);

const presetUrl = (name) => `/api/presets/${encodeURIComponent(name)}`;

export const loadSongSpec = (name) => getJson(`/api/songs/${encodeURIComponent(name)}`);
export const loadPresetSpec = (name) => getJson(presetUrl(name));
export const savePreset = (name, { spec, title, description = "" }) =>
  postJson(presetUrl(name), { spec, title: title || name, description });
/** Save a preset under its title. A title that's taken is an error isTitleTaken()
 *  knows, unless `replace` names the preset that has it (as saveSong). */
export const savePresetAsTitled = ({ title, spec, description, replace }) =>
  postJson("/api/presets", { title, spec, description, replace });
export const isTitleTaken = (err) => err.structured?.error_type === "title_taken";
export const deletePreset = (name) => send("DELETE", presetUrl(name));
export const saveSong = (song, replace) => postJson("/api/songs", { song, replace });
/** The document of the song a spec plays, and what it gives the controls. */
export const openSong = ({ song, song_yaml }) => postJson("/api/song/open", { spec: { song, song_yaml } });
/** An edited document as song_yaml, and what it gives the controls. */
export const emitSong = (song) => postJson("/api/song/emit", { song });
/** The song a spec plays as a song file that plays the same on the command line:
 *  { file_name, text }. `title` names a song without one; `soundfont`, if not the
 *  default, is the one it was heard with. */
export const exportSong = (spec, title, soundfont) =>
  postJson("/api/song/export", { spec, title, soundfont });
export const listSongs = () => getJson("/api/songs").then((d) => d.songs || []);
export const listPresets = () => getJson("/api/presets").then((d) => d.presets || []);
/** The Listen tab's demos, in order: { name, kind: "groove" | "song", title, description, seconds }. */
export const listDemos = () => getJson("/api/demos").then((d) => d.demos || []);
/** A groove demo's spec. A song demo opens as its song (loadSongSpec). */
export const loadDemoSpec = (name) => getJson(`/api/demos/${encodeURIComponent(name)}`);

/** The rack's controls, and where "+ New" and a new song start. */
export const fetchSchema = () => getJson("/api/schema");
/** A take: { midi (base64), tracks, duration, warnings, ... }. */
export const generate = (spec) => postJson("/api/generate", { spec });
/** Grooves, drum letters, step lengths, instruments and chord recipes. */
export const fetchVocab = () => getJson("/api/vocab");
export const fetchRecipes = () => getJson("/api/recipes").then((d) => d.recipes || []);
/** What the engine makes of a chord chart: each token's chords, or the error. */
export const parseKeys = (keys) => postJson("/api/parse-keys", { keys: keys || "" });
/** What the engine makes of a drum (or chord-rhythm) pattern, token by token. */
export const parsePerc = (pattern, kind) => postJson("/api/parse-perc", { pattern, kind });
/** The docs/ tree, by section, for the Docs tab. */
export const fetchDocs = () => getJson("/api/docs").then((d) => d.sections || []);
/** One doc's markdown. */
export const fetchDoc = (slug) => getJson(`/api/docs/${slug}`).then((d) => d.content || "");
