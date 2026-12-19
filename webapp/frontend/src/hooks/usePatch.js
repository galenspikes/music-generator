// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useRef, useState } from "react";
import { emitSong, loadPresetSpec, loadSongSpec, openSong, saveSong } from "../backend.js";
import { downloadAs, friendlyError, isSongSpec, slugify } from "../util.js";

// A seed keeps the rest of the music as it is while one control changes; without
// one, every render is a new take.
const FIRST_SEED = 42;

// First-load overrides on top of the schema defaults (the engine's ground state,
// musicgen/ground.py): a good-sounding start.
export const SEED_OVERRIDES = {
  keys: "C::maj7, A::min9, D::min7, G::13",
  instrument: "epiano",
  seconds: 16,
  bpm: 120,
  chord_len: "q",
  chords_order: "roundrobin",
  bass_style: "root",
  perc_main: "qb, eg, qc, eg",
  perc_interrupters: ["qk,er,qs,er"],
  perc_fill_rate: 0.2,
};

const BLANK_SONG = {
  title: "Untitled song",
  tempo: 120,
  defaults: { key: "C", mode: "major", instrument: "epiano", satb: "arpeggio", chord_length: "h" },
  sections: [
    { name: "A", repeat: 2, keys: "C::maj7, A::min7, D::min7, G::7", melody: "" },
  ],
};

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const schemaDefaults = (params) => Object.fromEntries(params.map((p) => [p.name, p.default]));

/** The patch: the spec the engine plays (CLI flag names → values), and where
 *  it came from: a song by name, or a title for anything else (a demo, a
 *  lead-sheet import, an imported settings file). Every way to replace it
 *  lives here.
 *
 *  Whatever is loaded starts from the same blank patch, so it sounds the same
 *  whatever was loaded before it.
 *
 *  The Song editor works on a draft: the document of the patch's song, or a
 *  blank one over a groove. It is kept here, so it's still there after a look at
 *  another tab. Playing or saving it makes it the patch's song, and everything
 *  that works on the patch (new takes, presets, export) then works on it.
 *
 *  `library` is the useLibrary() lists (for titles), and `showTab` switches
 *  tabs after a load. */
export function usePatch({ library, pushToast, showTab }) {
  const [spec, setSpec] = useState(null);
  const [currentSong, setCurrentSong] = useState(null);
  const [importedTitle, setImportedTitle] = useState(null);
  // { song, inPatch }: `inPatch` is the version the patch plays and what that
  // gives the controls, { song, spec }, or null if it doesn't play this song.
  const [draft, setDraft] = useState(null);
  const defaultsRef = useRef({}); // the engine's own, from the schema
  const loadsRef = useRef(0); // how many times the patch was replaced

  const title = currentSong
    ? (library.songs.find((s) => s.name === currentSong)?.title || currentSong)
    : (importedTitle || "untitled");

  const setField = (name) => (value) => setSpec((s) => ({ ...s, [name]: value }));

  /** Replace the patch with `values` over a blank one. It comes from the song
   *  named `song`, or from something else with a `title`, or from neither. */
  const replacePatch = (values, { song = null, title: otherTitle = null } = {}) => {
    setSpec({ ...defaultsRef.current, seed: FIRST_SEED, ...values });
    setCurrentSong(song);
    setImportedTitle(otherTitle);
    loadsRef.current += 1;
    // The draft was of the last song. One begun over a groove, and not played
    // yet, stays while you try other grooves.
    setDraft((d) => (d && !d.inPatch && !isSongSpec(values) ? d : null));
  };

  /** Start the draft, for the Song editor to show. */
  const openDraft = async () => {
    const load = loadsRef.current;
    const opened = isSongSpec(spec) ? await openSong(spec) : null;
    if (load !== loadsRef.current) return; // something else was loaded meanwhile
    const { song, song_spec: songSpec } = opened || { song: BLANK_SONG };
    setDraft((d) => d || { song, inPatch: opened && { song, spec: songSpec } });
  };

  const editDraft = (edit) => setDraft((d) => ({ ...d, song: edit(d.song) }));

  /** Make the draft the patch's song. Resolves to whether it is. */
  const playDraft = async () => {
    const { song, inPatch } = draft;
    const load = loadsRef.current;
    let emitted;
    try {
      emitted = await emitSong(song);
    } catch (e) {
      const { message, details } = friendlyError(e.message);
      pushToast({ type: "error", message: `Couldn't play the song — ${message}`,
        hint: e.structured?.suggestion || "", details });
      return false;
    }
    if (load !== loadsRef.current) return false;
    const { song_yaml: songYaml, song_spec: songSpec } = emitted;
    setSpec((s) => {
      if (!inPatch) return { ...defaultsRef.current, seed: FIRST_SEED, ...songSpec, song_yaml: songYaml };
      // An edit to the patch's song moves the controls it gives a new value;
      // the others stay where the user has them.
      const { song: _file, ...controls } = s;
      const moved = Object.entries(songSpec).filter(([k, v]) => !same(v, inPatch.spec[k]));
      return { ...controls, ...Object.fromEntries(moved), song_yaml: songYaml };
    });
    setCurrentSong(null);
    setImportedTitle(String(song.title || "Untitled song"));
    setDraft((d) => d && { ...d, inPatch: { song, spec: songSpec } });
    return true;
  };

  /** Save the draft as a user song, and play that version. Resolves to the name
   *  it was saved under. */
  const saveDraft = async () => {
    const { song, inPatch } = draft;
    const load = loadsRef.current;
    const { name } = await saveSong(String(song.title || "").trim() || "song", song);
    library.refreshSongs();
    const playsIt = song === inPatch?.song || await playDraft();
    if (playsIt && load === loadsRef.current) setCurrentSong(name);
    return name;
  };

  /** The first patch, from the schema the app booted with. */
  const initialize = (schema) => {
    defaultsRef.current = schemaDefaults(schema);
    replacePatch(SEED_OVERRIDES);
  };

  const loadFailed = (name) => (e) => {
    console.log("Load failed:", e.message);
    pushToast({ type: "error", message: `Couldn't load "${name}".`, details: String(e.message || e) });
  };

  // `notify` posts a "Loaded: …" toast for explicit user loads; boot-time
  // loads pass false so the app doesn't greet itself.
  const loadSong = (name, { notify = true } = {}) =>
    loadSongSpec(name).then((data) => {
      replacePatch(data.spec, { song: name });
      showTab("listen");
      if (notify) {
        const songTitle = library.songs.find((s) => s.name === name)?.title || name;
        pushToast({ type: "success", message: `Loaded: ${songTitle}` });
      }
    }).catch(loadFailed(name));

  const loadPreset = (name, { notify = true } = {}) =>
    loadPresetSpec(name).then((data) => {
      replacePatch(data.spec);
      showTab("listen");
      if (notify) {
        const presetTitle = library.presets.find((p) => p.name === name)?.title || name;
        pushToast({ type: "success", message: `Loaded: ${presetTitle}` });
      }
    }).catch(loadFailed(name));

  const loadDemo = (name) => {
    const demo = library.demos.find((d) => d.name === name);
    if (!demo) return;
    replacePatch(demo.spec, { title: demo.title });
    showTab("listen");
    pushToast({ type: "success", message: `Loaded: ${demo.title}`, hint: demo.description });
  };

  // A song document as YAML text (from the lead-sheet importer), with the
  // values it gives the controls. The rack has to show those: a control with
  // any other value would count as a change to the song.
  const loadSongYaml = (songYaml, songSpec, yamlTitle) => {
    replacePatch({ ...songSpec, song_yaml: songYaml }, { title: yamlTitle || "imported chart" });
    showTab("listen");
  };

  // "+ New": a fresh patch seeded to a good-sounding start.
  const newPatch = () => {
    replacePatch(SEED_OVERRIDES);
    setDraft(null);
    showTab("editor");
  };

  // Reset every control to the engine's own defaults, with a confirm: the
  // recover-from-a-mess button. Unlike "+ New", no SEED_OVERRIDES on top.
  const resetDefaults = () => {
    if (typeof window !== "undefined" &&
        !window.confirm("Reset all controls to their defaults?")) return;
    replacePatch({});
    pushToast({ type: "info", message: "Controls reset to defaults." });
  };

  // Export/import the controls as a portable JSON file, reusable across
  // sessions and shareable. Not a preset (which lives in storage): just the
  // control values, plus a name and timestamp for humans.
  const exportSettings = () => {
    const payload = { name: title, timestamp: new Date().toISOString(), controls: spec };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    downloadAs(url, `${slugify(title)}-settings.json`);
    URL.revokeObjectURL(url);
    pushToast({ type: "success", message: "Settings exported." });
  };

  const importSettings = (file) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const data = JSON.parse(String(reader.result));
        const controls = data.controls || data.spec || data;
        if (!controls || typeof controls !== "object") throw new Error("no controls in file");
        // Accept only keys the schema knows (and the song, if the file is of
        // one), so an old or foreign file can't inject junk into the spec.
        const known = new Set([...Object.keys(defaultsRef.current), "song", "song_yaml"]);
        const clean = Object.fromEntries(Object.entries(controls).filter(([k]) => known.has(k)));
        if (Object.keys(clean).length === 0) throw new Error("no recognized controls");
        replacePatch(clean, { title: data.name || "imported settings" });
        showTab("listen");
        pushToast({ type: "success", message: `Imported: ${data.name || file.name}` });
      } catch (e) {
        pushToast({ type: "error", message: "Couldn't read that settings file.",
          details: String(e.message || e) });
      }
    };
    reader.readAsText(file);
  };

  return {
    spec, setField, currentSong, title,
    draft, openDraft, editDraft, playDraft, saveDraft,
    initialize, loadSong, loadPreset, loadDemo, loadSongYaml,
    newPatch, resetDefaults, exportSettings, importSettings,
  };
}
