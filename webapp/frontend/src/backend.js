// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The instrument's calls to the backend (/api/...). In the browser build the
// same calls are answered in the page by the in-browser engine.

/** Parse a JSON response, or throw with the server's error detail. */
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

export const getJson = (url) => fetch(url).then(json);

const send = (method, url, payload) => fetch(url, {
  method,
  headers: { "content-type": "application/json" },
  body: payload === undefined ? undefined : JSON.stringify(payload),
}).then(json);

export const postJson = (url, payload) => send("POST", url, payload);

const presetUrl = (name) => `/api/presets/${encodeURIComponent(name)}`;

export const loadSongSpec = (name) => getJson(`/api/songs/${encodeURIComponent(name)}`);
export const loadPresetSpec = (name) => getJson(presetUrl(name));
export const savePreset = (name, { spec, title, description = "" }) =>
  postJson(presetUrl(name), { spec, title: title || name, description });
export const deletePreset = (name) => send("DELETE", presetUrl(name));
export const saveSong = (name, song) => postJson(`/api/songs/${encodeURIComponent(name)}`, { song });
/** The document of the song a spec plays, and what it gives the controls. */
export const openSong = ({ song, song_yaml }) => postJson("/api/song/open", { spec: { song, song_yaml } });
/** An edited document as song_yaml, and what it gives the controls. */
export const emitSong = (song) => postJson("/api/song/emit", { song });
export const listSongs = () => getJson("/api/songs").then((d) => d.songs || []);
export const listPresets = () => getJson("/api/presets").then((d) => d.presets || []);
