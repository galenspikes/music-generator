// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import {
  emitSong, exportSong, isTitleTaken, loadDemoSpec, loadPresetSpec, loadSongSpec, openSong, saveSong,
} from "@shared/backend.js";
import { count } from "@shared/visits.js";
import { downloadAs, friendlyError, isSongSpec, slugify } from "../util.js";

// A seed keeps the rest of the music as it is while one control changes; without
// one, every render is a new take.
const FIRST_SEED = 42;

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/** What the user sets in a spec. The song is the draft's business, and a new
 *  take isn't something to save. */
const controlsOf = ({ song: _song, song_yaml: _songYaml, seed: _seed, ...controls }) => controls;

const schemaDefaults = (params) => Object.fromEntries(params.map((p) => [p.name, p.default]));

/** The patch: the spec the engine plays (CLI flag names → values), and where
 *  it came from: a song by name, or a title for anything else (a preset,
 *  an imported settings file). Every way to replace it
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
 *  Nothing unsaved is replaced, or left behind with the page, without asking.
 *  Unsaved is a control moved since the patch was loaded or saved, or an edit
 *  to the song since then.
 *
 *  A demo opens as a song, or as a groove with its title, and `currentDemo` names
 *  it until the patch is something else: saved as the user's own, an edited song
 *  played, or anything else loaded. A demo itself is never written to.
 *
 *  `library` is the useLibrary() lists (for titles), and `showTab` switches
 *  tabs after a load. */
export function usePatch({ library, pushToast, showTab }) {
  const [spec, setSpec] = useState(null);
  const [currentSong, setCurrentSong] = useState(null);
  const [importedTitle, setImportedTitle] = useState(null);
  const [currentDemo, setCurrentDemo] = useState(null);
  // { song, saved, name, inPatch }: `saved` is the version last opened or saved,
  // `name` the user song it's kept in, if it is. `inPatch` is the version the
  // patch plays and what that gives the controls, { song, spec }, or null if it
  // doesn't play this song.
  const [draft, setDraft] = useState(null);
  const defaultsRef = useRef({}); // the engine's own, from the schema
  const startsRef = useRef({ groove: {}, song: null }); // where "+ New" and a new song start
  const loadsRef = useRef(0); // how many times the patch was replaced
  const asksRef = useRef(0); // and how many times that was asked for
  const cleanRef = useRef(null); // the spec with nothing unsaved in it

  const title = currentSong
    ? (library.songs.find((s) => s.name === currentSong)?.title || currentSong)
    : (importedTitle || "untitled");

  const setField = (name) => (value) => setSpec((s) => ({ ...s, [name]: value }));

  // For the loads, which have waited for an answer since they were rendered.
  const latest = useRef(null);
  useLayoutEffect(() => { latest.current = { spec, draft, title }; });

  // One begun over a groove, and not played yet, stays while you try others.
  const keepsDraft = (d, values) => !!d && !d.inPatch && !isSongSpec(values);

  const controlsEdited = () =>
    !same(controlsOf(latest.current.spec), controlsOf(cleanRef.current));

  /** What would be lost by replacing the patch, as a question, or "". */
  const unsavedQuestion = ({ draftStays = false } = {}) => {
    const { draft: d, title: name } = latest.current;
    const songEdited = d && !draftStays && !same(d.song, d.saved);
    if (!songEdited && !controlsEdited()) return "";
    const lost = songEdited ? d.song.title || "Untitled song" : name;
    return `Your changes to “${lost}” aren't saved. Discard them?`;
  };

  const mayReplace = (options) => {
    const question = unsavedQuestion(options);
    return !question || window.confirm(question);
  };

  // Closing or reloading the page: the browser asks, in its own words.
  useEffect(() => {
    const onLeave = (e) => {
      if (!latest.current.spec) return; // still booting
      // Leaving a text field is what sets it, so one being typed in counts.
      flushSync(() => document.activeElement?.blur());
      if (unsavedQuestion()) e.preventDefault();
    };
    window.addEventListener("beforeunload", onLeave);
    return () => window.removeEventListener("beforeunload", onLeave);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // unsavedQuestion reads refs only

  /** Something else is to be the patch. Returns a check for when it has loaded:
   *  is it still the last thing asked for? If not, it's dropped. */
  const ask = () => {
    const mine = asksRef.current += 1;
    return () => mine === asksRef.current;
  };

  /** Replace the patch, as replacePatch does, and show it, unless the user would
   *  rather keep what they have. Returns whether it did. */
  const open = (values, from) => {
    if (!mayReplace({ draftStays: keepsDraft(latest.current.draft, values) })) return false;
    replacePatch(values, from);
    showTab("listen");
    return true;
  };

  /** The patch was saved, under `name`. */
  const markSaved = (name) => {
    cleanRef.current = spec;
    if (!currentSong) setImportedTitle(name);
    setCurrentDemo(null); // the user's own copy now
    setDraft((d) => (d && d.song === d.inPatch?.song ? { ...d, saved: d.song } : d));
  };

  /** Replace the patch with `values` over a blank one. It comes from the song
   *  named `song`, or from something else with a `title`, or from neither, and
   *  is the demo named `demo`, if it is one. */
  const replacePatch = (values, { song = null, title: otherTitle = null, demo = null } = {}) => {
    ask(); // whatever is still loading was asked for before this
    cleanRef.current = { ...defaultsRef.current, seed: FIRST_SEED, ...values };
    setSpec(cleanRef.current);
    setCurrentSong(song);
    setImportedTitle(otherTitle);
    setCurrentDemo(demo);
    loadsRef.current += 1;
    setDraft((d) => (keepsDraft(d, values) ? d : null)); // it was of the last song
  };

  /** Start the draft, for the Song editor to show. */
  const openDraft = async () => {
    const load = loadsRef.current;
    const opened = isSongSpec(spec) ? await openSong(spec) : null;
    if (load !== loadsRef.current) return; // something else was loaded meanwhile
    const { song, song_spec: songSpec, written_out: writtenOut = null } = opened || { song: startsRef.current.song };
    const isMine = library.songs.some((s) => s.name === currentSong && s.user);
    // writtenOut: the song was written with blocks and form, and opens as its sections
    setDraft((d) => d || { song, saved: song, name: isMine ? currentSong : null, writtenOut,
                           inPatch: opened && { song, spec: songSpec } });
  };

  const editDraft = (edit) => setDraft((d) => ({ ...d, song: edit(d.song) }));

  /** Make the draft the patch's song. Resolves to whether it is. */
  const playDraft = async () => {
    const { song, inPatch } = draft;
    const isLast = ask();
    let emitted;
    try {
      emitted = await emitSong(song);
    } catch (e) {
      const { message, details } = friendlyError(e.message);
      pushToast({ type: "error", message: `Couldn't play the song — ${message}`,
        hint: e.structured?.suggestion || "", details });
      return false;
    }
    if (!isLast()) return false;
    if (!inPatch && !mayReplace({ draftStays: true })) return false; // it takes a groove's place
    const { song_yaml: songYaml, song_spec: songSpec } = emitted;
    const withSong = (s) => {
      if (!inPatch) return { ...defaultsRef.current, seed: FIRST_SEED, ...songSpec, song_yaml: songYaml };
      // An edit to the patch's song moves the controls it gives a new value;
      // the others stay where the user has them.
      const { song: _file, ...controls } = s;
      const moved = Object.entries(songSpec).filter(([k, v]) => !same(v, inPatch.spec[k]));
      return { ...controls, ...Object.fromEntries(moved), song_yaml: songYaml };
    };
    setSpec(withSong);
    cleanRef.current = withSong(cleanRef.current); // the song's own edits are the draft's
    setCurrentSong(null);
    setCurrentDemo(null);
    setImportedTitle(String(song.title || "Untitled song"));
    setDraft((d) => d && { ...d, inPatch: { song, spec: songSpec } });
    return true;
  };

  /** Save the draft as a user song, and play that version, unless that would
   *  drop an unsaved groove. Resolves to the title it was saved under, or null if
   *  another song has it and the user would rather keep that. */
  const saveDraft = async () => {
    const { song, inPatch, name: before } = draft;
    const load = loadsRef.current;
    let saved;
    try {
      saved = await saveSong(song, before);
    } catch (e) {
      if (!isTitleTaken(e)) throw e;
      const taken = String(song.title || "").trim() || "Untitled song";
      if (!window.confirm(`You already have a song called “${taken}”. Replace it?`)) return null;
      saved = await saveSong(song, e.structured.name);
    }
    count("saved");
    library.refreshSongs();
    if (load !== loadsRef.current) return saved.title;
    setDraft((d) => d && { ...d, saved: song, name: saved.name, writtenOut: null });
    const playsIt = song === inPatch?.song
      || ((inPatch || !controlsEdited()) && await playDraft());
    if (playsIt && load === loadsRef.current) { setCurrentSong(saved.name); setCurrentDemo(null); }
    return saved.title;
  };

  /** The first patch, from the schema the app booted with: the home sound.
   *  The schema also says where "+ New" and a new song start. */
  const initialize = ({ params, starts }) => {
    defaultsRef.current = schemaDefaults(params);
    startsRef.current = starts;
    replacePatch({});
  };

  const loadFailed = (name) => (e) => {
    console.log("Load failed:", e.message);
    pushToast({ type: "error", message: `Couldn't load "${name}".`, details: String(e.message || e) });
  };

  // `notify` posts a "Loaded: …" toast for explicit user loads; boot-time
  // loads pass false so the app doesn't greet itself. Each resolves to whether
  // it replaced the patch.
  const loadSong = (name, { notify = true, demo = null } = {}) => {
    const isLast = ask();
    return loadSongSpec(name).then((data) => {
      const opened = isLast() && open(data.spec, { song: name, demo });
      if (opened && notify) {
        const songTitle = library.songs.find((s) => s.name === name)?.title || name;
        pushToast({ type: "success", message: `Loaded: ${songTitle}` });
      }
      return opened;
    }).catch((e) => { loadFailed(name)(e); return false; });
  };

  /** Open a demo ({ name, kind, title }): a song as its song, a groove like a
   *  preset under its title. Resolves to whether it replaced the patch. */
  const loadDemo = (demo) => {
    if (demo.kind === "song") return loadSong(demo.name, { notify: false, demo: demo.name });
    const isLast = ask();
    return loadDemoSpec(demo.name)
      .then((data) => isLast() && open(data.spec, { title: demo.title, demo: demo.name }))
      .catch((e) => { loadFailed(demo.title)(e); return false; });
  };

  const loadPreset = (name, { notify = true } = {}) => {
    const isLast = ask();
    return loadPresetSpec(name).then((data) => {
      const presetTitle = library.presets.find((p) => p.name === name)?.title || name;
      if (isLast() && open(data.spec, { title: presetTitle }) && notify) {
        pushToast({ type: "success", message: `Loaded: ${presetTitle}` });
      }
    }).catch(loadFailed(name));
  };

  // "+ New": the groove the engine starts something new on (musicgen/ground.py).
  const newPatch = () => {
    if (!mayReplace()) return;
    replacePatch(startsRef.current.groove);
    setDraft(null);
    showTab("editor");
  };

  // Back home: every control at the engine's own default, which is the home
  // sound (musicgen/ground.py), with a confirm. Unlike "+ New", no groove on top.
  const goHome = () => {
    const draftStays = keepsDraft(draft, {});
    if (!window.confirm(unsavedQuestion({ draftStays }) || "Go back home? Every control goes back to where it starts.")) return;
    replacePatch({});
    pushToast({ type: "info", message: "Back home: one Cmaj7, held." });
  };

  /** Download the song that plays as a song file (.yml) that plays the same on the
   *  command line, the rack's changes written in. `heardWith` is the SoundFont it
   *  plays with here, if not the default. Resolves to the file's name, and whether
   *  the Song tab has changes that haven't played, which it leaves out. */
  const exportSongFile = async (heardWith) => {
    const { spec: playing, draft: shown, title: named } = latest.current;
    const { file_name: fileName, text } = await exportSong(playing, named, heardWith);
    const url = URL.createObjectURL(new Blob([text], { type: "application/x-yaml" }));
    downloadAs(url, fileName);
    URL.revokeObjectURL(url);
    return { fileName, unplayed: Boolean(shown?.inPatch && shown.song !== shown.inPatch.song) };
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

  /** Open the text of a song file, read and checked by the engine as the command
   *  line reads it: nothing changes unless it reads. It plays, and the Song tab
   *  shows it, unsaved, under its title, or the file's name if it has none. */
  const openSongFile = async (text, fileName, isLast) => {
    let opened;
    try {
      opened = await openSong({ song_yaml: text });
    } catch (e) {
      const { message, details } = friendlyError(e.message);
      pushToast({ type: "error", message: `Couldn't open ${fileName} — ${message}`,
        hint: e.structured?.suggestion || "", details });
      return;
    }
    if (!isLast()) return;
    const { song: read, song_spec: songSpec, written_out: writtenOut = null } = opened;
    const song = read.title ? read : { ...read, title: fileName.replace(/\.ya?ml$/i, "") };
    if (!open({ ...songSpec, song_yaml: text }, { title: String(song.title) })) return;
    setDraft({ song, saved: song, name: null, writtenOut, inPatch: { song, spec: songSpec } });
    pushToast({ type: "success", message: `Opened: ${song.title}` });
  };

  /** Import a settings file (.json, as Export writes it) or a song file (.yml). */
  const importSettings = (file) => {
    if (!file) return;
    const isLast = ask();
    const reader = new FileReader();
    reader.onload = () => {
      if (!isLast()) return;
      if (/\.ya?ml$/i.test(file.name)) {
        openSongFile(String(reader.result), file.name, isLast);
        return;
      }
      try {
        const data = JSON.parse(String(reader.result));
        const controls = data.controls || data.spec || data;
        if (!controls || typeof controls !== "object") throw new Error("no controls in file");
        // Accept only keys the schema knows (and the song, if the file is of
        // one), so an old or foreign file can't inject junk into the spec.
        const known = new Set([...Object.keys(defaultsRef.current), "song", "song_yaml"]);
        const clean = Object.fromEntries(Object.entries(controls).filter(([k]) => known.has(k)));
        if (Object.keys(clean).length === 0) throw new Error("no recognized controls");
        if (!open(clean, { title: data.name || "imported settings" })) return;
        pushToast({ type: "success", message: `Imported: ${data.name || file.name}` });
      } catch (e) {
        pushToast({ type: "error",
          message: "Couldn't read that file: Import takes a settings file (.json) or a song file (.yml).",
          details: String(e.message || e) });
      }
    };
    reader.readAsText(file);
  };

  return {
    spec, setField, currentSong, currentDemo, title,
    markSaved, draft, openDraft, editDraft, playDraft, saveDraft,
    initialize, loadSong, loadPreset, loadDemo,
    newPatch, goHome, exportSettings, importSettings, exportSongFile,
  };
}
