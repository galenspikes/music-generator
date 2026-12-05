// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Control, Slider } from "./controls.jsx";
import HarmonyEditor from "./HarmonyEditor.jsx";
import { PercField, PercList, GrooveSelect, GrooveMulti } from "./PercEditor.jsx";
import Docs from "./Docs.jsx";
import LeadSheetImport from "./LeadSheetImport.jsx";
import { useToasts, ToastStack } from "./Toast.jsx";
import SongEditor from "./SongEditor.jsx";

const GROUP_ORDER = [
  "Engine", "Harmony", "Voicing", "Bass", "Melody",
  "Percussion", "Dynamics", "Render", "More",
];

// Patchbay-style accent per rack module.
const GROUP_ACCENT = {
  Engine: "#46e0d0", Harmony: "#a98cff", Voicing: "#6aa8ff", Bass: "#ffb454",
  Melody: "#5ad17f", Percussion: "#ff6b9d", Dynamics: "#46c8e0",
  Render: "#9aa4b8", More: "#9aa4b8",
};

const PRESETS = [
  { label: "ii–V–I", keys: "C::maj7, A::min9, D::min7, G::13" },
  { label: "Quartal drift", keys: "D::quartal, E::quartal, G::quartal, A::quartal" },
  { label: "Slash / pedal", keys: "G::maj/C, F::7/Eb, C:1:maj/G, Am::min7" },
  { label: "Chart *N", keys: "[C::maj7, A::min7]*2, G:1:sus2add6*2" },
];

// First-load overrides on top of the schema defaults — a good-sounding start.
const SEED_OVERRIDES = {
  keys: "C::maj7, A::min9, D::min7, G::13",
  instrument: "epiano",
  seconds: 16,
  bpm: 120,
  seed: 42,
  chord_len: "q",
  chords_order: "roundrobin",
  bass_style: "root",
  perc_main: "qb, eg, qc, eg",
};

const pretty = (name) => name.replace(/_/g, " ");

// Mirrors generator_api.slugify() — good enough for a client-side preview and
// for URL-encoding; the server has final say on the actual saved filename.
const slugify = (text) => {
  const s = (text || "").trim().toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-").replace(/-{2,}/g, "-").replace(/^-+|-+$/g, "");
  return s || "untitled";
};

// The reserved preset name the app boots into, if the user has saved one —
// see generator_api.HOME_PRESET_NAME.
const HOME_PRESET = "home";

// Split a generation error into a short user-facing line and an optional raw
// "Details" body. The backend already returns human-written GenerationError
// text (never a stack trace), so the message stays as-is; details only carries
// the full string when it's long or multi-line, i.e. when there's more to see.
const friendlyError = (raw) => {
  const text = String(raw || "").trim() || "Something went wrong.";
  // Drop a leading Python exception-type prefix ("ValueError: ", "KeyError: ")
  // from the headline — a musician shouldn't have to read exception classes.
  // The untouched text still goes into "Details" for anyone who wants it.
  const firstLine = text.split("\n")[0].replace(/^[A-Za-z_][\w.]*Error:\s*/, "");
  const truncated = firstLine.length > 160;
  const message = truncated ? firstLine.slice(0, 157) + "…" : firstLine;
  const hasMore = truncated || text.includes("\n") || firstLine !== text;
  return { message, details: hasMore ? text : "" };
};

const matchesFilter = (query, ...fields) => {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return fields.some((f) => (f || "").toLowerCase().includes(q));
};

// Same soundfont for the main player and the instrument-preview player, so a
// preview actually matches what playback sounds like. These are the only two
// publicly-hosted soundfont directories in the browser-playable format
// html-midi-player expects (verified reachable; there is no larger public
// library of these — most .sf2 soundfonts are not usable here without an
// offline conversion step, see docs/design-notes/ui-ux-roadmap.md Thread D).
const SOUND_BANKS = [
  { id: "sgm_plus", label: "General MIDI",
    url: "https://storage.googleapis.com/magentadata/js/soundfonts/sgm_plus" },
  { id: "salamander", label: "Salamander Piano (piano only)",
    url: "https://storage.googleapis.com/magentadata/js/soundfonts/salamander",
    note: "Acoustic grand piano samples only — other instruments will be silent or wrong." },
];
const DEFAULT_SOUND_BANK = SOUND_BANKS[0].id;

export default function App() {
  const [params, setParams] = useState(null);
  const [spec, setSpec] = useState(null);
  const [grooves, setGrooves] = useState([]);
  // Drum-map letter → label (e.g. b → "Bass Drum 1"), from /api/vocab; powers
  // the drum legend and autocomplete in the percussion editor.
  const [drums, setDrums] = useState({});
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");
  // Wall-clock seconds since the current generate() started; drives the
  // elapsed-time readout (and a ">5s, hang on" reassurance) in the transport.
  const [elapsed, setElapsed] = useState(0);
  const genStartRef = useRef(0);
  const { toasts, push: pushToast, dismiss: dismissToast } = useToasts();
  const [tracks, setTracks] = useState([]);
  const [envelope, setEnvelope] = useState([]);
  // Panels start expanded. On phones, the module-picker below already shows
  // only one group's panel at a time (see the `activeModule` filter), so a
  // second, independent "start collapsed" flag here would just fight it —
  // switching modules would render the panel with its body still hidden.
  const [collapsed, setCollapsed] = useState({});
  const [downloadUrl, setDownloadUrl] = useState("");

  const [instruments, setInstruments] = useState([]);
  const [instrumentCatalog, setInstrumentCatalog] = useState([]);
  const [previewing, setPreviewing] = useState(false);
  const previewPlayerRef = useRef(null);

  // Sound bank is a playback setting, not part of the musical spec — it
  // doesn't get saved into presets/songs, just remembered locally.
  const [soundBank, setSoundBank] = useState(
    () => (typeof localStorage !== "undefined" && localStorage.getItem("mg_sound_bank")) || DEFAULT_SOUND_BANK
  );
  const [customSoundFont, setCustomSoundFont] = useState(
    () => (typeof localStorage !== "undefined" && localStorage.getItem("mg_custom_soundfont")) || ""
  );
  useEffect(() => {
    if (typeof localStorage !== "undefined") localStorage.setItem("mg_sound_bank", soundBank);
  }, [soundBank]);
  useEffect(() => {
    if (typeof localStorage !== "undefined") localStorage.setItem("mg_custom_soundfont", customSoundFont);
  }, [customSoundFont]);
  const soundFontUrl = soundBank === "custom"
    ? (customSoundFont || SOUND_BANKS[0].url)
    : (SOUND_BANKS.find((b) => b.id === soundBank)?.url || SOUND_BANKS[0].url);
  const [songs, setSongs] = useState([]);
  const [currentSong, setCurrentSong] = useState(null);
  const [importedTitle, setImportedTitle] = useState(null);
  const [presets, setPresets] = useState([]);
  const [demos, setDemos] = useState([]);
  const [tab, setTab] = useState("listen"); // "listen" | "library" | "editor" | "docs"
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [saveTitle, setSaveTitle] = useState("");
  const [saveDesc, setSaveDesc] = useState("");
  const [saveAsHome, setSaveAsHome] = useState(false);
  const [libraryFilter, setLibraryFilter] = useState("");
  const [activeModule, setActiveModule] = useState("Harmony"); // For mobile module picker
  const [showHelp, setShowHelp] = useState(false);       // keyboard-shortcuts overlay
  const [showWelcome, setShowWelcome] = useState(false); // first-visit onboarding

  const playerRef = useRef(null);
  const vizRef = useRef(null);
  const debounceRef = useRef(null);
  const reqIdRef = useRef(0);
  const importFileRef = useRef(null); // hidden <input type=file> for Import Settings

  // Switching banks mid-playback would otherwise mix old audio buffers with
  // newly-loaded samples — stop and let the player reload cleanly.
  useEffect(() => {
    try { playerRef.current && playerRef.current.stop(); } catch (_) { /* not ready yet */ }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [soundFontUrl]);

  // Load schema, vocab, songs, presets on mount.
  useEffect(() => {
    Promise.all([
      fetch("/api/schema").then((r) => r.json()),
      fetch("/api/vocab").then((r) => r.json()).catch(() => ({})),
      fetch("/api/songs").then((r) => r.json()).catch(() => ({ songs: [] })),
      fetch("/api/presets").then((r) => r.json()).catch(() => ({ presets: [] })),
      fetch("/api/demos").then((r) => r.json()).catch(() => ({ demos: [] })),
    ])
      .then(([schema, vocab, songsData, presetsData, demosData]) => {
        setParams(schema.params);
        setGrooves(vocab.grooves || []);
        setDrums(vocab.drums || {});
        setInstruments(vocab.instruments || []);
        setInstrumentCatalog(vocab.instrument_catalog || []);
        setSongs(songsData.songs || []);
        setPresets(presetsData.presets || []);
        setDemos(demosData.demos || []);

        const base = {};
        for (const p of schema.params) base[p.name] = p.default;
        const overrides = { ...SEED_OVERRIDES };
        if (vocab.perc_lib) overrides.perc_lib = vocab.perc_lib;
        setSpec({ ...base, ...overrides });
        setStatus("idle");

        // Boot into the user's home preset if they've set one (ui-homework.md:
        // "the home, or a user-defined home preset") — otherwise the opening demo.
        const hasHome = (presetsData.presets || []).some((p) => p.name === HOME_PRESET);
        if (hasHome) loadPreset(HOME_PRESET, { notify: false });
        else loadSong("kiss", { notify: false });
      })
      .catch((e) => { setError(String(e)); setStatus("error"); });
  }, []);

  const refreshPresets = () =>
    fetch("/api/presets").then((r) => r.json())
      .then((data) => setPresets(data.presets || [])).catch(() => {});

  // Load a song by name. `notify` posts a "Loaded: …" toast for explicit user
  // loads; boot-time loads pass false so the app doesn't greet itself.
  const loadSong = (name, { notify = true } = {}) => {
    fetch(`/api/songs/${encodeURIComponent(name)}`)
      .then((r) => r.json())
      .then((data) => {
        setCurrentSong(name);
        setImportedTitle(null);
        // Merge song spec with current base params. A stale song_yaml from a
        // previous lead-sheet import would otherwise win over this song (the
        // backend prefers inline song_yaml over a song path) — clear it first.
        setSpec((s) => {
          if (!s) return s;
          const clean = { ...s };
          delete clean.song_yaml;
          return { ...clean, ...data.spec };
        });
        setTab("listen");
        if (notify) {
          const title = songs.find((s) => s.name === name)?.title || name;
          pushToast({ type: "success", message: `Loaded: ${title}` });
        }
      })
      .catch((e) => {
        console.log("Song load failed:", e.message);
        pushToast({ type: "error", message: `Couldn't load "${name}".`, details: String(e.message || e) });
      });
  };

  // Load a preset by name (see loadSong for the `notify` convention).
  const loadPreset = (name, { notify = true } = {}) => {
    fetch(`/api/presets/${encodeURIComponent(name)}`)
      .then((r) => r.json())
      .then((data) => {
        setCurrentSong(null);
        setImportedTitle(null);
        setSpec((s) => {
          const clean = { ...s };
          delete clean.song_yaml;
          delete clean.song;
          return { ...clean, ...data.spec };
        });
        setTab("listen");
        if (notify) {
          const title = presets.find((p) => p.name === name)?.title || name;
          pushToast({ type: "success", message: `Loaded: ${title}` });
        }
      })
      .catch((e) => {
        console.log("Preset load failed:", e.message);
        pushToast({ type: "error", message: `Couldn't load "${name}".`, details: String(e.message || e) });
      });
  };

  // Load a bundled theory demo. Unlike a preset (which layers over whatever
  // is loaded), a demo is laid over the engine defaults, so nothing from the
  // previous patch leaks into the illustration.
  const loadDemo = (name) => {
    const demo = demos.find((d) => d.name === name);
    if (!demo) return;
    setCurrentSong(null);
    setImportedTitle(demo.title);
    setSpec({ ...defaultsSpec(), ...demo.spec });
    setTab("listen");
    pushToast({ type: "success", message: `Loaded: ${demo.title}`, hint: demo.description });
  };

  // Save current spec as a preset. `slug` is what's used in the URL (and thus
  // the filename); `title` is the free-text display name.
  const savePresetAs = async (slug, title, description, spec_) => {
    const res = await fetch(`/api/presets/${encodeURIComponent(slug)}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ spec: spec_, title: title || slug, description }),
    });
    if (!res.ok) throw new Error(`save failed: HTTP ${res.status}`);
  };

  const handleSavePreset = async (title) => {
    if (!spec) return;
    try {
      await savePresetAs(slugify(title), title, saveDesc, spec);
      if (saveAsHome) await savePresetAs(HOME_PRESET, title, saveDesc, spec);
      await refreshPresets();
      setShowSaveDialog(false);
      setSaveTitle("");
      setSaveDesc("");
      setSaveAsHome(false);
    } catch (e) {
      console.log("Save failed:", e.message);
    }
  };

  const handleDeletePreset = async (name, ev) => {
    ev.stopPropagation(); // don't trigger the card's onClick (load)
    if (typeof window !== "undefined" &&
        !window.confirm(`Delete preset "${name}"?`)) return;
    try {
      await fetch(`/api/presets/${encodeURIComponent(name)}`, { method: "DELETE" });
      await refreshPresets();
    } catch (e) {
      console.log("Delete failed:", e.message);
    }
  };

  const handleSetAsHome = async (name, ev) => {
    ev.stopPropagation();
    try {
      const r = await fetch(`/api/presets/${encodeURIComponent(name)}`);
      const data = await r.json();
      const meta = presets.find((p) => p.name === name);
      await savePresetAs(HOME_PRESET, meta?.title || name, meta?.description || "", data.spec);
      await refreshPresets();
    } catch (e) {
      console.log("Set-as-home failed:", e.message);
    }
  };

  const setField = (name) => (value) =>
    setSpec((s) => ({ ...s, [name]: value }));

  // A spec of just the engine's own schema defaults. perc_lib is carried over
  // from the live spec so library-groove lookups keep resolving server-side
  // (it's an absolute path handed to us at boot, not a musical default).
  const defaultsSpec = () => {
    const base = {};
    for (const p of params) base[p.name] = p.default;
    if (spec && spec.perc_lib) base.perc_lib = spec.perc_lib;
    return base;
  };

  // "+ New" — a fresh patch seeded to a good-sounding start (SEED_OVERRIDES).
  const newPatch = () => {
    setSpec({ ...defaultsSpec(), ...SEED_OVERRIDES });
    setCurrentSong(null);
    setImportedTitle(null);
    setTab("editor");
  };

  // Reset every control to the engine's own defaults (the argparse schema),
  // with a confirm — the recover-from-a-mess button (plan 4.1). Distinct from
  // "+ New", which layers the friendlier SEED_OVERRIDES on top.
  const resetDefaults = () => {
    if (typeof window !== "undefined" &&
        !window.confirm("Reset all controls to their defaults?")) return;
    setSpec(defaultsSpec());
    setCurrentSong(null);
    setImportedTitle(null);
    pushToast({ type: "info", message: "Controls reset to defaults." });
  };

  const currentTitle = () =>
    (currentSong ? (songs.find((s) => s.name === currentSong)?.title || currentSong)
      : (importedTitle || "untitled"));

  // Export/import the current controls as a portable JSON file (plan 4.4) —
  // reusable across sessions and shareable. Not a preset (which lives on the
  // server); just the control values, plus a name/timestamp for humans.
  const exportSettings = () => {
    const name = currentTitle();
    const payload = { name, timestamp: new Date().toISOString(), controls: spec };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `${slugify(name)}-settings.json`; a.click();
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
        // Accept only keys the schema knows, so an old/foreign file can't
        // inject junk into the spec.
        const known = new Set(params.map((p) => p.name));
        const clean = {};
        for (const [k, v] of Object.entries(controls)) if (known.has(k)) clean[k] = v;
        if (Object.keys(clean).length === 0) throw new Error("no recognized controls");
        setSpec((s) => ({ ...s, ...clean }));
        setCurrentSong(null);
        setImportedTitle(data.name || "imported settings");
        setTab("listen");
        pushToast({ type: "success", message: `Imported: ${data.name || file.name}` });
      } catch (e) {
        pushToast({ type: "error", message: "Couldn't read that settings file.",
          details: String(e.message || e) });
      }
    };
    reader.readAsText(file);
  };

  // Transport actions reused by both buttons and keyboard shortcuts.
  const togglePlay = () => {
    const p = playerRef.current;
    if (!p) return;
    try { if (p.playing) p.stop(); else p.start(); } catch (_) { /* not ready */ }
  };
  const downloadMidi = () => {
    if (!downloadUrl) return;
    const a = document.createElement("a");
    a.href = downloadUrl; a.download = "music-generator.mid"; a.click();
  };

  // Load a generate/generate-song response into the (shared, mounted) player.
  const applyMidi = (data) => {
    const bytes = Uint8Array.from(atob(data.midi), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: "audio/midi" }));
    if (playerRef.current) { try { playerRef.current.stop(); } catch (_) {} playerRef.current.src = url; }
    if (vizRef.current) vizRef.current.src = url;
    setDownloadUrl((old) => { if (old) URL.revokeObjectURL(old); return url; });
    setTracks(data.tracks || []);
    setEnvelope(data.envelope || []);
  };

  // POST a generate-style request and return the parsed JSON. The backend
  // returns a structured error detail ({error_type, message, suggestion,
  // code}); keep the string fallback for any endpoint (or older server) that
  // still sends a bare detail.
  async function postForMidi(url, payload) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const j = await res.json().catch(() => ({}));
      const d = j.detail;
      if (d && typeof d === "object") {
        const e = new Error(d.message || `HTTP ${res.status}`);
        e.structured = d;
        throw e;
      }
      throw new Error((typeof d === "string" && d) || `HTTP ${res.status}`);
    }
    return res.json();
  }

  // Show a failed generation: status line + toast. Structured errors get a
  // friendly headline + a 💡 suggestion, with the stable error code tucked
  // into the collapsible Details.
  const reportGenError = (err) => {
    setError(String(err.message || err));
    setStatus("error");
    const s = err.structured;
    if (s) {
      const { message } = friendlyError(s.message);
      pushToast({
        type: "error",
        message: `Couldn't generate — ${message}`,
        hint: s.suggestion || "",
        details: s.code ? `${s.code}\n${s.message}` : s.message,
      });
    } else {
      const { message, details } = friendlyError(err.message || err);
      pushToast({ type: "error", message: `Couldn't generate — ${message}`, details });
    }
  };

  async function generate(curSpec) {
    const body = curSpec || spec;
    if (!body) return;
    const myId = ++reqIdRef.current;
    genStartRef.current = Date.now();
    setElapsed(0);
    setStatus("generating");
    setError("");
    try {
      const data = await postForMidi("/api/generate", { spec: body });
      if (myId !== reqIdRef.current) return;
      applyMidi(data);
      setStatus("ready");
      // Song mode has its own per-section durations — args.seconds plays no
      // part in it (generator_api ignores it for songs). Sync the Engine
      // panel's "seconds" to the song's real length so it doesn't keep
      // showing whatever unrelated value was left over from the chord path.
      if (data.mode === "song" && typeof data.duration_seconds === "number") {
        const rounded = Math.round(data.duration_seconds);
        setSpec((s) => (s.seconds === rounded ? s : { ...s, seconds: rounded }));
      }
    } catch (err) {
      if (myId === reqIdRef.current) reportGenError(err);
    }
  }

  // Play one short, undecorated snippet through the chosen instrument — a
  // literal Cmaj7 via the engine's `vamp` shorthand (frozen voicing, no
  // drums, no interrupters) so the timbre is all you hear, rather than adding
  // a second synthesis path for previews.
  async function previewInstrument(instrumentValue) {
    if (!instrumentValue || previewing) return;
    setPreviewing(true);
    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          spec: {
            vamp: "C::maj7", chord_len: "h", seconds: 1.5,
            bpm: 120, seed: 1, instrument: instrumentValue,
          },
        }),
      });
      if (!res.ok) return;
      const data = await res.json();
      const bytes = Uint8Array.from(atob(data.midi), (c) => c.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: "audio/midi" }));
      const player = previewPlayerRef.current;
      if (!player) return;
      try { player.stop(); } catch (_) {}
      const onLoad = () => {
        player.removeEventListener("load", onLoad);
        try { player.start(); } catch (_) {}
      };
      player.addEventListener("load", onLoad);
      player.src = url;
    } catch (_) {
      // best-effort preview; a failed preview shouldn't disturb the editor
    } finally {
      setPreviewing(false);
    }
  }

  // Render an edited song document (from the Song editor) and jump to Listen.
  async function generateSong(songDoc) {
    const myId = ++reqIdRef.current;
    genStartRef.current = Date.now();
    setElapsed(0);
    setStatus("generating");
    setError("");
    try {
      const data = await postForMidi("/api/generate-song", { song: songDoc });
      if (myId !== reqIdRef.current) return;
      applyMidi(data);
      setStatus("ready");
      setTab("listen");
    } catch (err) {
      if (myId === reqIdRef.current) reportGenError(err);
    }
  }

  const refreshSongs = () =>
    fetch("/api/songs").then((r) => r.json())
      .then((d) => setSongs(d.songs || [])).catch(() => {});

  // Unlock Web Audio on the first user gesture. Browsers (and especially
  // cross-origin iframes like the Hugging Face Space embed) start the shared
  // AudioContext suspended; without an explicit resume the midi-player reports
  // "playing" while the audio clock never advances — i.e. play does nothing.
  useEffect(() => {
    const unlock = async () => {
      try {
        if (window.Tone) {
          if (window.Tone.start) await window.Tone.start();
          const ctx = window.Tone.getContext ? window.Tone.getContext().rawContext
                                             : window.Tone.context;
          if (ctx && ctx.state === "suspended" && ctx.resume) await ctx.resume();
        }
      } catch (_) { /* best-effort */ }
    };
    const opts = { capture: true };
    window.addEventListener("pointerdown", unlock, opts);
    window.addEventListener("keydown", unlock, opts);
    return () => {
      window.removeEventListener("pointerdown", unlock, opts);
      window.removeEventListener("keydown", unlock, opts);
    };
  }, []);

  // Always live: debounce-regenerate on any spec change. Text/token fields
  // commit on blur (not per keystroke), so this won't fire mid-chord.
  useEffect(() => {
    if (!spec) return;
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => generate(spec), 320);
    return () => clearTimeout(debounceRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spec]);

  // Tick the elapsed-time readout while a generate is in flight. genStartRef is
  // stamped in generate(); we stop ticking (but keep the final value) the moment
  // status leaves "generating".
  useEffect(() => {
    if (status !== "generating") return;
    setElapsed((Date.now() - genStartRef.current) / 1000);
    const id = setInterval(
      () => setElapsed((Date.now() - genStartRef.current) / 1000), 100);
    return () => clearInterval(id);
  }, [status]);

  // First-visit welcome overlay (plan 1.1), remembered per-browser. Auto-
  // dismisses after 8s so it never blocks a returning user who ignores it.
  useEffect(() => {
    if (typeof localStorage === "undefined") return;
    if (!localStorage.getItem("mg_seen_welcome")) setShowWelcome(true);
  }, []);
  const dismissWelcome = () => {
    setShowWelcome(false);
    try { localStorage.setItem("mg_seen_welcome", "1"); } catch (_) { /* private mode */ }
  };
  useEffect(() => {
    if (!showWelcome) return;
    const id = setTimeout(dismissWelcome, 8000);
    return () => clearTimeout(id);
  }, [showWelcome]);

  // Global keyboard shortcuts (plan 4.2). Deliberately does NOT hijack the
  // browser's Cmd/Ctrl+R (reload) — Reset stays a button. Ignored while typing
  // in a field, except Escape (which closes overlays). Depends on downloadUrl
  // so Cmd/Ctrl+S grabs the current MIDI, not a stale blob.
  useEffect(() => {
    const onKey = (e) => {
      const t = e.target;
      const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" ||
        t.tagName === "SELECT" || t.isContentEditable);
      if (e.key === "Escape") { setShowHelp(false); setShowWelcome(false); return; }
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key === "Enter") { e.preventDefault(); togglePlay(); return; }
      if (mod && (e.key === "s" || e.key === "S")) { e.preventDefault(); downloadMidi(); return; }
      if (!typing && e.key === "?") { e.preventDefault(); setShowHelp((v) => !v); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [downloadUrl]);

  const grouped = useMemo(() => {
    if (!params) return [];
    const by = {};
    for (const p of params) (by[p.group] ||= []).push(p);
    return GROUP_ORDER.filter((g) => by[g]).map((g) => [g, by[g]]);
  }, [params]);

  if (!spec || !params) {
    return <div className="boot">{error ? `error: ${error}` : "booting the rack…"}</div>;
  }

  return (
    <div className="rack">
      <header className="topbar">
        <div className="brand">
          <span className="logo">◇</span>
          <div>
            <h1>MUSIC&nbsp;GENERATOR</h1>
            <p>a token-DSL music box · every knob exposed</p>
            <p className="byline">
              by <a href="https://github.com/galenspikes">Galen Spikes</a>
            </p>
          </div>
        </div>
        <nav className="topnav">
          <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">Home</a>
          <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">Chords</a>
          <a href="https://galenspikes.github.io/music-generator/chordbuilder/" target="_blank" rel="noreferrer">ChordBuilder</a>
          <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">GitHub</a>
        </nav>
        <div className="transport">
          <div className="transport-bpm" title="Tempo">
            <span className="transport-bpm-label">BPM</span>
            <Slider value={spec.bpm} min={40} max={300} step={1} onChange={setField("bpm")} />
          </div>
          <SoundBankPicker bank={soundBank} onBankChange={setSoundBank}
            customUrl={customSoundFont} onCustomUrlChange={setCustomSoundFont} />
          <button className="run" title="reroll the seed for a fresh variation"
            onClick={() => setField("seed")(Math.floor(Math.random() * 999999))}>
            ⚄ new take
          </button>
          <span className={`lamp lamp-${status}`} />
          <span className="statustext">
            {status === "generating" ? `generating ${elapsed.toFixed(1)}s` : status}
          </span>
          {status === "generating" && elapsed > 5 && (
            <span className="gen-reassure" role="status">
              complex parameters — hang on…
            </span>
          )}
          <button className="help-btn" title="Keyboard shortcuts (?)"
            aria-label="keyboard shortcuts" onClick={() => setShowHelp(true)}>?</button>
        </div>
      </header>

      <ToastStack toasts={toasts} onDismiss={dismissToast} />


      <nav className="tabbar">
        <button className={"tab" + (tab === "listen" ? " on" : "")} onClick={() => setTab("listen")}>▸ Listen</button>
        <button className={"tab" + (tab === "library" ? " on" : "")} onClick={() => setTab("library")}>◈ Library</button>
        <button className={"tab" + (tab === "song" ? " on" : "")} onClick={() => setTab("song")}>♫ Song</button>
        <button className={"tab" + (tab === "editor" ? " on" : "")} onClick={() => setTab("editor")}>⚙ Editor</button>
        <button className={"tab" + (tab === "docs" ? " on" : "")} onClick={() => setTab("docs")}>❐ Docs</button>
      </nav>

      <div className="songbar">
        <span className="song-current">
          {currentSong ? (songs.find((s) => s.name === currentSong)?.title || currentSong)
            : (importedTitle || "untitled")}
        </span>
        <div className="song-actions">
          <button className="btn-new" onClick={newPatch}>+ New</button>
          <button className="btn-save" onClick={() => setShowSaveDialog(true)}>Save</button>
          <button className="btn-ghost" title="Reset all controls to defaults"
            onClick={resetDefaults}>⟲ Reset</button>
          <button className="btn-ghost" title="Export these settings as a JSON file"
            onClick={exportSettings}>⤓ Export</button>
          <button className="btn-ghost" title="Import settings from a JSON file"
            onClick={() => importFileRef.current && importFileRef.current.click()}>⤒ Import</button>
          <input ref={importFileRef} type="file" accept="application/json,.json"
            style={{ display: "none" }}
            onChange={(e) => { importSettings(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
      </div>

      <section className={"deck" + (tab === "listen" ? "" : " tab-hidden")}>
        <div className="player-wrap">
          <midi-player
            ref={playerRef}
            sound-font={soundFontUrl}
            visualizer="#viz"
          />
          <Waveform envelope={envelope} />
          <midi-visualizer ref={vizRef} id="viz" type="piano-roll" />
          {/* Hidden — plays instrument-preview snippets without disturbing the
              main player's song/state. */}
          <midi-player ref={previewPlayerRef} sound-font={soundFontUrl} style={{ display: "none" }} />
          <div className="deck-foot">
            <div className="stems">
              {tracks.map((t) => (
                <span className="stem" key={t.index}>{t.name}<b>{t.notes}</b></span>
              ))}
            </div>
            {downloadUrl && <a className="dl" href={downloadUrl} download="music-generator.mid">⤓ MIDI</a>}
          </div>
        </div>
        <div className="presets">
          {PRESETS.map((p) => (
            <button key={p.label} className="preset" title={p.keys}
              onClick={() => setField("keys")(p.keys)}>{p.label}</button>
          ))}
        </div>
      </section>

      {tab === "library" && (
        <section className="library-page">
          <input
            className="textfield mono lib-filter"
            placeholder="filter songs & presets…"
            value={libraryFilter}
            onChange={(e) => setLibraryFilter(e.target.value)}
          />
          <div className="lib-section">
            <div className="lib-section-label">Import lead sheet</div>
            <LeadSheetImport onLoad={(songYaml, title) => {
              setCurrentSong(null);
              setImportedTitle(title || "imported chart");
              setSpec((s) => {
                const clean = { ...s };
                delete clean.song;
                return { ...clean, song_yaml: songYaml };
              });
              setTab("listen");
            }} />
          </div>
          {[
            { key: "mysongs", label: "My Songs", items: songs.filter((s) => s.user), onOpen: loadSong, active: currentSong },
            { key: "songs", label: "Songs", items: songs.filter((s) => !s.user), onOpen: loadSong, active: currentSong },
            ...[...new Set(demos.map((d) => d.category))].map((cat) => ({
              key: `theory-${cat}`, label: `Theory · ${cat}`, closed: true,
              items: demos.filter((d) => d.category === cat), onOpen: loadDemo, active: null,
            })),
            { key: "presets", label: "Presets", items: presets, onOpen: loadPreset, active: null, presets: true },
          ].map((f) => ({ ...f, items: f.items.filter((it) => matchesFilter(libraryFilter, it.title, it.description)) }))
            .filter((f) => f.items.length > 0).map((f) => (
            // Theory folders start closed (33 rows), but open while filtering.
            <details className="lib-folder" key={f.key} open={!f.closed || !!libraryFilter}>
              <summary className="lib-folder-head">
                <span className="lib-folder-caret">▸</span>
                <span className="lib-folder-name">{f.label}</span>
                <span className="lib-folder-count">{f.items.length}</span>
              </summary>
              <div className="lib-table" role="list">
                {f.items.map((it) => (
                  // A div, not a <button>: preset rows carry their own action
                  // buttons, and buttons can't nest.
                  <div
                    key={it.name}
                    role="listitem"
                    tabIndex={0}
                    className={"lib-row" + (f.active === it.name ? " active" : "")}
                    onClick={() => f.onOpen(it.name)}
                    onKeyDown={(ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); f.onOpen(it.name); } }}
                    title={it.description || it.title || it.name}
                  >
                    <span className="lib-row-title">
                      {f.presets && it.name === HOME_PRESET && <span className="lib-home-badge" title="loads on startup">⌂</span>}
                      {it.title || it.name}
                    </span>
                    <span className="lib-row-desc">{it.description || ""}</span>
                    <span className="lib-row-meta">{it.saved ? it.saved.slice(0, 10) : ""}</span>
                    <span className="lib-row-actions">
                      {f.presets && it.name !== HOME_PRESET && (
                        <button className="lib-card-action" title="set as home (loads on startup)"
                          onClick={(ev) => handleSetAsHome(it.name, ev)}>⌂</button>
                      )}
                      {f.presets && (
                        <button className="lib-card-action lib-card-delete" title="delete preset"
                          onClick={(ev) => handleDeletePreset(it.name, ev)}>×</button>
                      )}
                    </span>
                  </div>
                ))}
              </div>
            </details>
          ))}
        </section>
      )}

      {tab === "editor" && (
        <>
          <main className="modules">
            {grouped.map(([group, ps]) => {
              const isMobile = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width: 640px)").matches;
              if (isMobile && group !== activeModule) return null;
              return (
                <Panel
                  key={group}
                  group={group}
                  accent={GROUP_ACCENT[group] || "#9aa4b8"}
                  collapsed={!!collapsed[group]}
                  onToggle={() => setCollapsed((c) => ({ ...c, [group]: !c[group] }))}
                >
                  {ps.map((p) => (
                    <Param key={p.name} param={p} value={spec[p.name]}
                      onChange={setField(p.name)} grooves={grooves} instruments={instruments}
                      instrumentCatalog={instrumentCatalog} drums={drums}
                      onPreviewInstrument={previewInstrument} previewing={previewing} />
                  ))}
                </Panel>
              );
            })}
          </main>

          {typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width: 640px)").matches && (
            <div className="module-picker">
              <div className="module-picker-handle" />
              <div className="module-picker-grid">
                {grouped.map(([group]) => (
                  <button
                    key={group}
                    className={`module-picker-btn ${activeModule === group ? "active" : ""}`}
                    onClick={() => setActiveModule(group)}
                  >
                    {group}
                  </button>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {tab === "song" && (
        <SongEditor
          currentSong={currentSong}
          instruments={instruments}
          status={status}
          onGenerate={generateSong}
          onSaved={(name) => { refreshSongs(); setCurrentSong(name); }}
        />
      )}

      {tab === "docs" && <Docs spec={spec} setField={setField} setTab={setTab} />}

      {showSaveDialog && (
        <div className="modal-overlay" onClick={() => setShowSaveDialog(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>Save as Preset</h3>
            <div className="modal-field">
              <label>Preset name:</label>
              <input
                type="text"
                placeholder="My Cool Groove"
                value={saveTitle}
                onChange={(e) => setSaveTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && saveTitle) {
                    handleSavePreset(saveTitle);
                  }
                }}
              />
              {saveTitle && <div className="modal-hint">saves as: {slugify(saveTitle)}</div>}
            </div>
            <div className="modal-field">
              <label>Description:</label>
              <textarea
                placeholder="(optional)"
                value={saveDesc}
                onChange={(e) => setSaveDesc(e.target.value)}
                rows={3}
              />
            </div>
            <label className="modal-checkbox">
              <input type="checkbox" checked={saveAsHome}
                onChange={(e) => setSaveAsHome(e.target.checked)} />
              Also use as my home preset (loads on startup)
            </label>
            <div className="modal-actions">
              <button onClick={() => { setShowSaveDialog(false); setSaveAsHome(false); }}>Cancel</button>
              <button onClick={() => {
                if (saveTitle) handleSavePreset(saveTitle);
              }} disabled={!saveTitle}>Save</button>
            </div>
          </div>
        </div>
      )}

      {showWelcome && (
        <div className="modal-overlay" onClick={dismissWelcome}>
          <div className="modal welcome" onClick={(e) => e.stopPropagation()}>
            <h3>Welcome to the Music Generator</h3>
            <p className="welcome-teaser">Edit a chord or turn a knob — it regenerates
              and plays instantly.</p>
            <div className="modal-actions">
              <button className="welcome-primary"
                onClick={() => { dismissWelcome(); setTab("listen"); }}>
                ▸ Play the demo
              </button>
              <button onClick={() => { dismissWelcome(); newPatch(); }}>
                Start fresh
              </button>
            </div>
            <div className="welcome-hint">Press <kbd>?</kbd> any time for keyboard shortcuts.</div>
          </div>
        </div>
      )}

      {showHelp && (
        <div className="modal-overlay" onClick={() => setShowHelp(false)}>
          <div className="modal shortcuts" onClick={(e) => e.stopPropagation()}>
            <h3>Keyboard shortcuts</h3>
            <ul className="shortcut-list">
              <li><span><kbd>⌘/Ctrl</kbd> + <kbd>Enter</kbd></span> Play / stop</li>
              <li><span><kbd>⌘/Ctrl</kbd> + <kbd>S</kbd></span> Download MIDI</li>
              <li><span><kbd>?</kbd></span> Show / hide this help</li>
              <li><span><kbd>Esc</kbd></span> Close dialogs</li>
            </ul>
            <p className="shortcut-note">Reset, Export and Import live in the bar above
              the player.</p>
            <div className="modal-actions">
              <button onClick={() => setShowHelp(false)}>Close</button>
            </div>
          </div>
        </div>
      )}

      <footer className="footer">
        <div className="credit">
          Music Generator — © 2026 <strong>Galen Spikes</strong> · MIT licensed ·{" "}
          <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">home</a> ·{" "}
          <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">chords</a> ·{" "}
          <a href="https://galenspikes.github.io/music-generator/chordbuilder/" target="_blank" rel="noreferrer">chord builder</a> ·{" "}
          <a href="https://galenspikes.github.io/music-generator/docs/" target="_blank" rel="noreferrer">docs</a> ·{" "}
          <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">github</a>
        </div>
        <div className="credit-sub">
          in-process seam · {params.length} parameters · browser-MIDI preview
        </div>
      </footer>
    </div>
  );
}

/* Time-bucketed note-density envelope from /api/generate — a lightweight
   "waveform" reading (webapp-ui-design.md), not a precise analytical chart:
   one hue, no legend (single series), no gridlines/tooltip — matches the
   decorative level-meter convention of a real synth/DAW waveform strip. */
function Waveform({ envelope }) {
  if (!envelope || envelope.length === 0) return null;
  return (
    <div className="waveform" role="img" aria-label="note-density envelope over time">
      {envelope.map((v, i) => (
        <div key={i} className="waveform-bar" style={{ height: `${Math.max(4, v * 100)}%` }} />
      ))}
    </div>
  );
}

function Panel({ group, accent, collapsed, onToggle, children }) {
  return (
    <section className="panel" style={{ "--accent": accent }}>
      <div className="panel-head" onClick={onToggle}>
        <span className="panel-led" />
        <span className="panel-name">{group}</span>
        <span className="panel-chevron">{collapsed ? "▸" : "▾"}</span>
      </div>
      {!collapsed && <div className="panel-body">{children}</div>}
    </section>
  );
}

const SPECIAL = {
  keys: (v, oc) => <HarmonyEditor value={v} onChange={oc} />,
  perc_main: (v, oc, ctx) => <PercField value={v} kind="drums" onChange={oc} drums={ctx.drums} />,
  perc_interrupters: (v, oc, ctx) => <PercList value={v} kind="drums" onChange={oc} drums={ctx.drums} />,
  chord_interrupters: (v, oc) => <PercList value={v} kind="chord" onChange={oc} />,
};

/* Which sound bank the browser plays through — a playback setting (not saved
   into presets/songs). Only two public banks exist in the format the player
   can load; a custom-URL field covers anyone hosting their own. */
function SoundBankPicker({ bank, onBankChange, customUrl, onCustomUrlChange }) {
  const current = SOUND_BANKS.find((b) => b.id === bank);
  return (
    <div className="soundbank">
      <select className="dropdown soundbank-select" value={bank}
        onChange={(e) => onBankChange(e.target.value)} title="Sound bank (browser playback)">
        {SOUND_BANKS.map((b) => <option key={b.id} value={b.id}>{b.label}</option>)}
        <option value="custom">Custom URL…</option>
      </select>
      {bank === "custom" && (
        <input
          className="textfield mono soundbank-url"
          placeholder="https://.../soundfont-dir"
          value={customUrl}
          onChange={(e) => onCustomUrlChange(e.target.value)}
        />
      )}
      {current?.note && (
        <span className="info soundbank-note" data-tip={current.note} tabIndex={0}
          role="button" aria-label={current.note}>⚠</span>
      )}
    </div>
  );
}

/* The friendly short aliases (epiano, strings, ...) stay a plain text+datalist
   field — quick to type, and still accepts a raw GM number. "browse" reveals
   the full 128-instrument GM catalog grouped by family, filterable, with a
   preview button per instrument and on the current selection. */
function InstrumentPicker({ value, instruments, catalog = [], onChange,
                           onPreview, previewing }) {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState("");

  const groups = React.useMemo(() => {
    const q = filter.trim().toLowerCase();
    const byFamily = new Map();
    for (const entry of catalog) {
      if (q && !entry.name.toLowerCase().includes(q) &&
          !entry.family.toLowerCase().includes(q)) continue;
      if (!byFamily.has(entry.family)) byFamily.set(entry.family, []);
      byFamily.get(entry.family).push(entry);
    }
    return byFamily;
  }, [catalog, filter]);

  const current = String(value ?? "").trim().toLowerCase();

  return (
    <div className="instrument-picker">
      <div className="instrument-row">
        <input
          className="textfield mono" list="instrument-list"
          value={value ?? ""} spellCheck={false}
          placeholder="epiano, strings, 0–127…"
          onChange={(e) => onChange(e.target.value)}
        />
        <button className="preview-btn" title="preview this sound"
          disabled={previewing || !value} onClick={() => onPreview(value)}>
          {previewing ? "…" : "▶"}
        </button>
        <button className={"browse-toggle" + (open ? " on" : "")}
          onClick={() => setOpen((o) => !o)}>
          {open ? "close" : "browse ▾"}
        </button>
      </div>
      <datalist id="instrument-list">
        {instruments.map((name) => <option key={name} value={name} />)}
      </datalist>
      {open && (
        <div className="instrument-browser">
          <input
            className="textfield mono" placeholder="filter by name or family…"
            value={filter} onChange={(e) => setFilter(e.target.value)}
          />
          <div className="instrument-groups">
            {groups.size === 0 && <div className="instrument-empty">no matches</div>}
            {[...groups.entries()].map(([family, entries]) => (
              <div className="instrument-group" key={family}>
                <div className="instrument-group-label">{family}</div>
                <div className="instrument-group-items">
                  {entries.map((e) => (
                    <button
                      key={e.program}
                      className={"ichip" + (current === e.name.toLowerCase() ? " on" : "")}
                      title={`GM ${e.program}`}
                      onClick={() => onChange(e.name)}
                    >
                      <span
                        className="ichip-play"
                        title={`preview ${e.name}`}
                        onClick={(ev) => { ev.stopPropagation(); onPreview(e.name); }}
                      >▶</span>
                      {e.name}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const VOICES = ["soprano", "alto", "tenor", "bass"];

/* Per-voice instrument override (--voice-instrument VOICE=NAME), as four
   compact pickers instead of the generic "type VOICE=NAME, hit enter" taglist. */
function VoiceInstrumentPicker({ value = [], instruments, onChange, onPreview }) {
  const map = {};
  for (const entry of value || []) {
    const s = String(entry);
    const eq = s.indexOf("=");
    if (eq > 0) map[s.slice(0, eq).trim()] = s.slice(eq + 1).trim();
  }
  const setVoice = (voice, name) => {
    const next = VOICES
      .map((v) => [v, v === voice ? name : map[v]])
      .filter(([, n]) => n)
      .map(([v, n]) => `${v}=${n}`);
    onChange(next);
  };
  return (
    <div className="voice-instruments">
      {VOICES.map((voice) => (
        <div className="voice-row" key={voice}>
          <span className="voice-name">{voice}</span>
          <input
            className="textfield mono" list="instrument-list"
            value={map[voice] || ""} spellCheck={false}
            placeholder="(same as main)"
            onChange={(e) => setVoice(voice, e.target.value)}
          />
          {map[voice] && (
            <button className="preview-btn" title={`preview ${voice}`}
              onClick={() => onPreview(map[voice])}>▶</button>
          )}
        </div>
      ))}
    </div>
  );
}

function Param({ param, value, onChange, grooves, instruments, instrumentCatalog,
                drums, onPreviewInstrument, previewing }) {
  // Preset-groove pickers (perc_main_key / perc_intr_keys) — discoverable
  // dropdowns/chips instead of blank text fields.
  if (param.name === "perc_main_key") {
    return (
      <div className="param">
        <div className="param-label">
          <span>{pretty(param.name)}</span>
          {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
        </div>
        <div className="param-control">
          <GrooveSelect value={value} grooves={grooves} onChange={onChange} />
        </div>
      </div>
    );
  }
  if (param.name === "perc_intr_keys") {
    return (
      <div className="param wide">
        <div className="param-label">
          <span>{pretty(param.name)}</span>
          {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
        </div>
        <GrooveMulti value={value} grooves={grooves} onChange={onChange} />
      </div>
    );
  }
  if (param.name === "instrument") {
    return (
      <div className="param wide">
        <div className="param-label">
          <span>{pretty(param.name)}</span>
          {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
        </div>
        <InstrumentPicker value={value} instruments={instruments}
          catalog={instrumentCatalog} onChange={onChange}
          onPreview={onPreviewInstrument} previewing={previewing} />
      </div>
    );
  }
  if (param.name === "voice_instrument") {
    return (
      <div className="param wide">
        <div className="param-label">
          <span>{pretty(param.name)}</span>
          {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
        </div>
        <VoiceInstrumentPicker value={value} instruments={instruments}
          onChange={onChange} onPreview={onPreviewInstrument} />
      </div>
    );
  }

  const special = SPECIAL[param.name];
  if (special) {
    return (
      <div className="param wide">
        <div className="param-label">
          <span>{pretty(param.name)}</span>
          {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
        </div>
        {special(value, onChange, { drums })}
      </div>
    );
  }
  const wide = ["text", "taglist", "chips"].includes(param.control) || param.multiline;
  return (
    <div className={"param" + (wide ? " wide" : "")}>
      <div className="param-label">
        <span>{pretty(param.name)}</span>
        {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
      </div>
      <div className="param-control">
        <Control param={param} value={value} onChange={onChange} />
      </div>
    </div>
  );
}
