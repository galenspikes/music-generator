// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Standalone ChordBuilder instrument (part of Capricorn): a
// tap-driven progression builder plus a saved-progression library, sharing
// the FastAPI backend used by the main song-generator webapp but otherwise
// independent of it.
import React, { useEffect, useRef, useState } from "react";
import Builder from "./Builder.jsx";
import Library from "./Library.jsx";
import SaveDialog from "./SaveDialog.jsx";
import Monitor from "./Monitor.jsx";
import ChartStrip from "./ChartStrip.jsx";
import { fetchRecipes } from "@shared/api.js";
import { TELL_ME_URL, WHAT_IS_COUNTED, count } from "@shared/visits.js";
import { saveProgression, listProgressions, nameExists } from "./progressionStore.js";
import { INSTRUMENTS } from "./audio.js";
import { blocksToKeys, blocksToModes, toBlocks } from "./tokenFormat.js";

const EMPTY_STATUS = {
  playing: false,
  label: "",
  pos: -1,
  total: 0,
  mode: "",
  stepCount: 0,
  summary: "",
  blocks: [],
};

const DRAFT_KEY = "chords_draft_v1";
const INSTRUMENT_KEY = "chords_instrument_v1";
const DEFAULT_BPM = 96;

// "2026-07-05 new #3" — scoped to today's date, counting up from whatever's
// already saved under today so re-opening Save repeatedly doesn't collide.
function suggestDefaultTitle(existingTitles) {
  const today = new Date().toISOString().slice(0, 10);
  const prefix = `${today} new #`;
  const used = existingTitles
    .filter((t) => t.startsWith(prefix))
    .map((t) => parseInt(t.slice(prefix.length), 10))
    .filter((n) => !isNaN(n));
  const next = used.length ? Math.max(...used) + 1 : 1;
  return `${prefix}${next}`;
}

// The current in-progress progression persists to localStorage (separate
// from the explicit Save-to-Library flow) so a reload or PWA relaunch
// resumes where you left off instead of silently losing unsaved work.
function loadDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return null;
    const d = JSON.parse(raw);
    if (typeof d.keys !== "string") return null;
    // Deleted since, in another tab: it isn't saved any more.
    return nameExists(d.currentName) ? d : { ...d, currentName: null, savedSnapshot: null };
  } catch {
    return null;
  }
}

function loadInstrument() {
  try {
    const v = localStorage.getItem(INSTRUMENT_KEY);
    return INSTRUMENTS.some((i) => i.id === v) ? v : INSTRUMENTS[0].id;
  } catch {
    return INSTRUMENTS[0].id;
  }
}

// These are conveniences: with storage full or turned off, the app still works
// (saving to the library says so).
function remember(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* nothing to do */
  }
}

// A progression's chords as the Builder will write them back, so opening one
// doesn't look like changing it.
function chordsIn(progression) {
  const blocks = toBlocks(progression.keys, progression.modes);
  return { keys: blocksToKeys(blocks), modes: blocksToModes(blocks) };
}

const sameList = (a, b) => JSON.stringify(a) === JSON.stringify(b);

export default function App() {
  const [tab, setTab] = useState("build");
  const [recipes, setRecipes] = useState([]);
  const [instrumentId, setInstrumentId] = useState(loadInstrument);

  const draft = useRef(loadDraft()).current;

  // `loaded` holds what the Builder should initialize from; bumping loadNonce
  // remounts the Builder (via a React `key`) so it re-reads these on an
  // explicit Load/New — NOT on every render, which is what previously made
  // switching to the Library tab and back silently drop in-progress edits
  // (Builder/Library used to be conditionally rendered, so switching tabs
  // unmounted Builder entirely; now both stay mounted and are just hidden
  // via CSS, so Builder's internal state survives the trip).
  const [loaded, setLoaded] = useState(() => ({
    ...chordsIn(draft || { keys: "" }),
    title: draft?.title || "",
    tags: draft?.tags || [],
  }));
  const [bpm, setBpm] = useState(draft?.bpm || DEFAULT_BPM);
  const [currentName, setCurrentName] = useState(draft?.currentName || null);
  const [savedSnapshot, setSavedSnapshot] = useState(draft?.savedSnapshot || null);
  const [loadNonce, setLoadNonce] = useState(0);
  const [current, setCurrent] = useState({ keys: loaded.keys, modes: loaded.modes });
  const [saveOpen, setSaveOpen] = useState(false);
  const [suggestedTitle, setSuggestedTitle] = useState("");
  const [titleHint, setTitleHint] = useState("");
  const [confirmNew, setConfirmNew] = useState(false);
  const [status, setStatus] = useState(EMPTY_STATUS);
  const draftTimer = useRef(null);

  const instrumentLabel = (INSTRUMENTS.find((i) => i.id === instrumentId) || INSTRUMENTS[0]).label;

  useEffect(() => {
    fetchRecipes().then(setRecipes).catch(() => {});
  }, []);

  useEffect(() => {
    remember(INSTRUMENT_KEY, instrumentId);
  }, [instrumentId]);

  useEffect(() => {
    clearTimeout(draftTimer.current);
    draftTimer.current = setTimeout(() => {
      remember(
        DRAFT_KEY,
        JSON.stringify({
          ...current,
          title: loaded.title,
          tags: loaded.tags,
          bpm,
          currentName,
          savedSnapshot,
        })
      );
    }, 500);
    return () => clearTimeout(draftTimer.current);
  }, [current, loaded.title, loaded.tags, bpm, currentName, savedSnapshot]);

  // Whether there's anything here the library doesn't have: changes to a saved
  // progression, or any chords in one that was never saved.
  const dirty =
    currentName && savedSnapshot
      ? current.keys !== savedSnapshot.keys ||
        !sameList(current.modes, savedSnapshot.modes) ||
        loaded.title !== savedSnapshot.title ||
        bpm !== savedSnapshot.bpm ||
        !sameList(loaded.tags, savedSnapshot.tags)
      : !!current.keys;

  const handleLoad = (progression) => {
    const nextBpm = progression.tempo || DEFAULT_BPM;
    const tags = progression.tags || [];
    const chords = chordsIn(progression);
    setLoaded({ ...chords, title: progression.title, tags });
    setBpm(nextBpm);
    setCurrentName(progression.name);
    setSavedSnapshot({ ...chords, title: progression.title, tags, bpm: nextBpm });
    setLoadNonce((n) => n + 1);
    setConfirmNew(false);
    setTab("build");
  };

  // Saving updates the open progression, under a new title if it was given one,
  // unless the user asked for a new copy. Rejects if it wasn't saved; the dialog
  // stays open and says why.
  const handleSave = async ({ title, tags, asNew, replace }) => {
    const saved = await saveProgression(
      asNew ? null : currentName,
      { ...current, title, tags, tempo: bpm },
      { replace, copy: asNew }
    );
    count("saved");
    setSaveOpen(false);
    setLoaded((l) => ({ ...l, title, tags }));
    setCurrentName(saved.name);
    setSavedSnapshot({ ...current, title, tags, bpm });
  };

  // The chords stay open, as a progression that isn't saved.
  const handleDeleted = (name) => {
    if (name !== currentName) return;
    setCurrentName(null);
    setSavedSnapshot(null);
  };

  // Fetches the current library's titles to pick the next "yyyy-mm-dd new #n"
  // before opening the dialog, so the default is already correct when it
  // appears (rather than patching it in after the dialog is already open). The
  // hint (placeholder) defaults to the current progression's chord summary,
  // which the sticky Save button relies on since it has no local `segments`.
  const handleSaveRequest = async (hint) => {
    setTitleHint(hint != null ? hint : status.summary || "");
    try {
      const items = await listProgressions();
      setSuggestedTitle(suggestDefaultTitle(items.map((p) => p.title || "")));
    } catch {
      setSuggestedTitle(suggestDefaultTitle([]));
    }
    setSaveOpen(true);
  };

  const startNew = () => {
    setLoaded({ keys: "", modes: [], title: "", tags: [] });
    setBpm(DEFAULT_BPM);
    setCurrentName(null);
    setSavedSnapshot(null);
    setLoadNonce((n) => n + 1);
    setConfirmNew(false);
    setTab("build");
  };

  const handleNewClick = () => (dirty ? setConfirmNew(true) : startNew());

  return (
    <div className="app">
      <div className="app-top">
        <header className="app-header">
          <div className="app-brand">
            <span className="app-title">ChordBuilder</span>
            <span className="app-subtitle">part of Capricorn</span>
          </div>
          <nav className="app-tabs">
            <button className={"app-tab" + (tab === "build" ? " on" : "")} onClick={() => setTab("build")}>
              Build
            </button>
            <button className={"app-tab" + (tab === "library" ? " on" : "")} onClick={() => setTab("library")}>
              Library
            </button>
          </nav>
        </header>

        {tab === "build" && (
          <div className="build-status">
            <span className="build-status-name">
              {currentName ? loaded.title : "new progression"}
              {dirty && (
                <span className="dirty-dot" title="unsaved changes">
                  {" "}
                  •
                </span>
              )}
            </span>
            {confirmNew ? (
              <span className="new-confirm">
                discard unsaved changes?
                <button className="mini-btn danger" onClick={startNew}>
                  yes
                </button>
                <button className="mini-btn" onClick={() => setConfirmNew(false)}>
                  cancel
                </button>
              </span>
            ) : (
              <div className="build-status-actions">
                <button className="new-btn" onClick={handleNewClick}>
                  + new
                </button>
                <button className="save-btn-top" onClick={() => handleSaveRequest()} disabled={!current.keys}>
                  ⤓ Save
                </button>
              </div>
            )}
          </div>
        )}

        {tab === "build" && (
          <Monitor {...status} instrumentLabel={instrumentLabel} bpm={bpm} />
        )}
        {tab === "build" && <ChartStrip blocks={status.blocks} />}
      </div>

      <main className="app-main">
        <div className={tab === "build" ? "" : "tab-hidden"}>
          <Builder
            key={loadNonce}
            initialKeys={loaded.keys}
            initialModes={loaded.modes}
            recipes={recipes}
            instrumentId={instrumentId}
            setInstrumentId={setInstrumentId}
            bpm={bpm}
            setBpm={setBpm}
            onChange={setCurrent}
            onStatus={setStatus}
          />
        </div>
        <div className={tab === "library" ? "" : "tab-hidden"}>
          <Library
            onLoad={handleLoad}
            onDeleted={handleDeleted}
            currentName={currentName}
            unsaved={dirty}
            active={tab === "library"}
          />
        </div>
      </main>

      {saveOpen && (
        <SaveDialog
          onClose={() => setSaveOpen(false)}
          onSave={handleSave}
          defaultTitle={loaded.title || suggestedTitle}
          titleHint={titleHint}
          defaultTags={loaded.tags}
          isExisting={!!currentName}
        />
      )}

      <footer className="app-footer">
        <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">home</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/app/" target="_blank" rel="noreferrer">full instrument</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">
          chord reference
        </a>{" "}
        · <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">github</a> ·{" "}
        <a href={TELL_ME_URL} target="_blank" rel="noreferrer">tell me what you made</a>
        <p>{WHAT_IS_COUNTED}</p>
      </footer>
    </div>
  );
}
