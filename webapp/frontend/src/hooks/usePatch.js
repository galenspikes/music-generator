// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useState } from "react";
import { loadPresetSpec, loadSongSpec } from "../backend.js";
import { downloadAs, slugify } from "../util.js";

// First-load overrides on top of the schema defaults (the engine's ground state,
// musicgen/ground.py): a good-sounding start.
export const SEED_OVERRIDES = {
  keys: "C::maj7, A::min9, D::min7, G::13",
  instrument: "epiano",
  seconds: 16,
  bpm: 120,
  seed: 42,
  chord_len: "q",
  chords_order: "roundrobin",
  bass_style: "root",
  perc_main: "qb, eg, qc, eg",
  perc_interrupters: ["qk,er,qs,er"],
  perc_fill_rate: 0.2,
};

const schemaDefaults = (params) => Object.fromEntries(params.map((p) => [p.name, p.default]));

/** The patch: the spec the engine plays (CLI flag names → values), and where
 *  it came from: a song by name, or a title for anything else (a demo, a
 *  lead-sheet import, an imported settings file). Every way to replace it
 *  lives here.
 *
 *  `params` is the parameter schema, `library` the useLibrary() lists (for
 *  titles), and `showTab` switches tabs after a load. */
export function usePatch({ params, library, pushToast, showTab }) {
  const [spec, setSpec] = useState(null);
  const [currentSong, setCurrentSong] = useState(null);
  const [importedTitle, setImportedTitle] = useState(null);

  const title = currentSong
    ? (library.songs.find((s) => s.name === currentSong)?.title || currentSong)
    : (importedTitle || "untitled");

  const setField = (name) => (value) => setSpec((s) => ({ ...s, [name]: value }));

  // A spec of just the engine's own schema defaults. perc_lib is carried over
  // from the live spec so library-groove lookups keep resolving server-side
  // (it's an absolute path handed to us at boot, not a musical default).
  const defaultsSpec = () => {
    const base = schemaDefaults(params);
    if (spec && spec.perc_lib) base.perc_lib = spec.perc_lib;
    return base;
  };

  // A new source: no song, or a song by name; any other source has a title.
  const setSource = (song, otherTitle = null) => {
    setCurrentSong(song);
    setImportedTitle(otherTitle);
  };

  /** The first patch, from the schema the app booted with. */
  const initialize = (schema, percLib) => {
    const overrides = { ...SEED_OVERRIDES };
    if (percLib) overrides.perc_lib = percLib;
    setSpec({ ...schemaDefaults(schema), ...overrides });
  };

  const loadFailed = (name) => (e) => {
    console.log("Load failed:", e.message);
    pushToast({ type: "error", message: `Couldn't load "${name}".`, details: String(e.message || e) });
  };

  // `notify` posts a "Loaded: …" toast for explicit user loads; boot-time
  // loads pass false so the app doesn't greet itself.
  const loadSong = (name, { notify = true } = {}) =>
    loadSongSpec(name).then((data) => {
      setSource(name);
      // A stale song_yaml from a previous lead-sheet import would otherwise
      // win over this song (the backend prefers inline song_yaml over a song
      // path): clear it first.
      setSpec((s) => {
        if (!s) return s;
        const clean = { ...s };
        delete clean.song_yaml;
        return { ...clean, ...data.spec };
      });
      showTab("listen");
      if (notify) {
        const songTitle = library.songs.find((s) => s.name === name)?.title || name;
        pushToast({ type: "success", message: `Loaded: ${songTitle}` });
      }
    }).catch(loadFailed(name));

  const loadPreset = (name, { notify = true } = {}) =>
    loadPresetSpec(name).then((data) => {
      setSource(null);
      setSpec((s) => {
        const clean = { ...s };
        delete clean.song_yaml;
        delete clean.song;
        return { ...clean, ...data.spec };
      });
      showTab("listen");
      if (notify) {
        const presetTitle = library.presets.find((p) => p.name === name)?.title || name;
        pushToast({ type: "success", message: `Loaded: ${presetTitle}` });
      }
    }).catch(loadFailed(name));

  // Unlike a preset (which layers over whatever is loaded), a demo is laid
  // over the engine defaults, so nothing from the previous patch leaks into
  // the illustration.
  const loadDemo = (name) => {
    const demo = library.demos.find((d) => d.name === name);
    if (!demo) return;
    setSource(null, demo.title);
    setSpec({ ...defaultsSpec(), ...demo.spec });
    showTab("listen");
    pushToast({ type: "success", message: `Loaded: ${demo.title}`, hint: demo.description });
  };

  // A song document as YAML text (from the lead-sheet importer), with the
  // values it gives the controls. The rack has to show those: a control left
  // at the previous patch's value would count as a change to the song.
  const loadSongYaml = (songYaml, songSpec, yamlTitle) => {
    setSource(null, yamlTitle || "imported chart");
    setSpec((s) => {
      const clean = { ...s };
      delete clean.song;
      return { ...clean, ...songSpec, song_yaml: songYaml };
    });
    showTab("listen");
  };

  // "+ New": a fresh patch seeded to a good-sounding start.
  const newPatch = () => {
    setSpec({ ...defaultsSpec(), ...SEED_OVERRIDES });
    setSource(null);
    showTab("editor");
  };

  // Reset every control to the engine's own defaults, with a confirm: the
  // recover-from-a-mess button. Unlike "+ New", no SEED_OVERRIDES on top.
  const resetDefaults = () => {
    if (typeof window !== "undefined" &&
        !window.confirm("Reset all controls to their defaults?")) return;
    setSpec(defaultsSpec());
    setSource(null);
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
        // Accept only keys the schema knows, so an old or foreign file can't
        // inject junk into the spec.
        const known = new Set(params.map((p) => p.name));
        const clean = Object.fromEntries(Object.entries(controls).filter(([k]) => known.has(k)));
        if (Object.keys(clean).length === 0) throw new Error("no recognized controls");
        setSpec((s) => ({ ...s, ...clean }));
        setSource(null, data.name || "imported settings");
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
    spec, setSpec, setField, currentSong, setCurrentSong, title,
    initialize, loadSong, loadPreset, loadDemo, loadSongYaml,
    newPatch, resetDefaults, exportSettings, importSettings,
  };
}
