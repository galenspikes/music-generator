// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
//
// The web instrument. This component wires state to the page: the hooks own
// the state (the patch, the library, rendering, playback settings), and each
// tab is its own component.
import React, { useEffect, useRef, useState } from "react";
import Docs from "./Docs.jsx";
import EditorRack from "./EditorRack.jsx";
import Footer from "./Footer.jsx";
import LibraryPage from "./LibraryPage.jsx";
import ListenDeck from "./ListenDeck.jsx";
import SongBar from "./SongBar.jsx";
import SongEditor from "./SongEditor.jsx";
import TabBar from "./TabBar.jsx";
import Topbar from "./Topbar.jsx";
import { ToastStack, useToasts } from "./Toast.jsx";
import { SavePresetDialog, ShortcutsDialog } from "./dialogs.jsx";
import { fetchSchema, fetchVocab, listDemos, listPresets, listSongs } from "@shared/backend.js";
import { copyProgressions } from "./chordbuilderProgressions.js";
import { useAudioUnlock } from "./hooks/useAudioUnlock.js";
import { useGeneration } from "./hooks/useGeneration.js";
import { strikeSpec, useAudition, useInstrumentPreview } from "./hooks/useAudition.js";
import { useKeyboardShortcuts } from "./hooks/useKeyboardShortcuts.js";
import { useLibrary } from "./hooks/useLibrary.js";
import { usePatch } from "./hooks/usePatch.js";
import { useSoundFont } from "./hooks/useSoundFont.js";
import { DEFAULT_FONT } from "@shared/sound/sound.js";
import { HOME_PRESET, isSongSpec } from "./util.js";

const EMPTY_VOCAB = { grooves: [], drums: {}, lengths: {}, instruments: [], instrumentCatalog: [], feels: {},
  mix: { parts: [], sends: [], start: {}, pan_positions: {} } };

export default function App() {
  const [params, setParams] = useState(null);
  // Grooves, drum letters (b → "Bass Drum 1"), step lengths, instruments, feels and
  // the mix's parts, from /api/vocab.
  const [vocab, setVocab] = useState(EMPTY_VOCAB);
  const [bootError, setBootError] = useState("");
  // "#chords" in the address (the home page's "Just chords", and where
  // /chordbuilder/ leads) opens the chord editor, in build mode, once.
  const chordsFirst = useRef(window.location.hash === "#chords");
  const [tab, setTab] = useState(chordsFirst.current ? "editor" : "listen"); // listen | library | song | editor | docs
  // Generate & Play shows the Listen tab once the take is in, unless another
  // tab was opened meanwhile.
  const listenNext = useRef(false);
  // A demo pressed on the shelf plays as soon as its take is in.
  const playNext = useRef(false);
  const openTab = (name) => { listenNext.current = false; setTab(name); };
  const [showSave, setShowSave] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  // Kept here rather than in the tabs, so they survive switching tabs.
  const [libraryFilter, setLibraryFilter] = useState("");
  const [rackView, setRackView] = useState({ module: "Chords" });

  // How long the last take runs. Not part of the patch: changing the patch
  // renders it again, which would stop the player.
  const [takeSeconds, setTakeSeconds] = useState(null);

  const { toasts, push: pushToast, dismiss: dismissToast } = useToasts();
  const library = useLibrary();
  const patch = usePatch({ library, pushToast, showTab: openTab });
  const generation = useGeneration(pushToast);
  const preview = useInstrumentPreview();
  const audition = useAudition();
  const soundFont = useSoundFont(pushToast);
  const { spec } = patch;

  useAudioUnlock();
  useKeyboardShortcuts({
    onEscape: () => { setShowHelp(false); setShowSave(false); },
    onTogglePlay: generation.togglePlay,
    onDownload: generation.downloadMidi,
    onToggleHelp: () => setShowHelp((v) => !v),
    spacePlays: tab !== "docs", // there it turns the page
  });

  useEffect(() => {
    if (chordsFirst.current) window.history.replaceState(null, "", window.location.pathname + window.location.search);
  }, []);

  // Boot: the schema, vocab and library, then the user's home preset if they
  // have saved one. Otherwise it opens on the home sound, with the demos under it.
  useEffect(() => {
    Promise.all([
      fetchSchema(),
      fetchVocab(),
      listSongs().catch(() => []),
      listPresets().catch(() => []),
      listDemos().catch(() => []),
    ])
      .then(([schema, v, songs, presets, demos]) => {
        setParams(schema.params);
        setVocab({
          grooves: v.grooves, drums: v.drums, lengths: v.lengths,
          instruments: v.instruments, instrumentCatalog: v.instrument_catalog, feels: v.feels,
          mix: v.mix,
        });
        library.replace({ songs, presets, demos });
        patch.initialize(schema);
        const hasHome = presets.some((p) => p.name === HOME_PRESET);
        if (hasHome) patch.loadPreset(HOME_PRESET, { notify: false });
        copyProgressions().then(({ done, error }) => {
          const some = (n) => `${n} progression${n === 1 ? "" : "s"}`;
          if (done) {
            library.refreshPresets();
            pushToast({ type: "success", ttl: 10000,
              message: `${some(done)} saved in ChordBuilder ${done === 1 ? "is" : "are"} in your Library now.` });
          }
          if (error) {
            pushToast({ type: "error",
              message: `Some progressions saved in ChordBuilder couldn't be copied to your Library: ${error} It tries again next time.` });
          }
        });
      })
      .catch((e) => setBootError(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Always live: re-render the take shortly after any change to the spec.
  // Text and token fields commit on blur, so this won't fire mid-chord.
  useEffect(() => {
    if (!spec) return;
    let current = true; // until the spec changes again
    const id = setTimeout(async () => {
      const data = await generation.render(spec);
      if (!current) return;
      if (data) {
        setTakeSeconds(Math.round(data.duration_seconds));
        if (listenNext.current) openTab("listen");
        if (playNext.current) { playNext.current = false; generation.playerRef.current?.startWhenReady(); }
      } else if (data === null) {
        listenNext.current = false; // it failed: stay where it can be fixed
        playNext.current = false;
      }
    }, 320);
    return () => { current = false; clearTimeout(id); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spec]);

  const playSong = async () => {
    if (await patch.playDraft()) listenNext.current = true;
  };

  // A demo from the shelf: open it, then play the take once it's in.
  const playDemo = async (demo) => {
    const opened = await patch.loadDemo(demo);
    if (opened) playNext.current = true;
    return opened;
  };

  // "open ›": the demo, where it's made: a groove on the rack, a song in the Song tab.
  const openDemo = async (demo) => {
    if (patch.currentDemo !== demo.name && !(await patch.loadDemo(demo))) return;
    openTab(demo.kind === "song" ? "song" : "editor");
  };

  if (!spec || !params) {
    return <div className="boot">{bootError ? `error: ${bootError}` : "booting the rack…"}</div>;
  }

  // A song brings its own chords and lengths, so the controls for those are
  // greyed out while one is loaded. `seconds` shows the song's real length.
  const isSong = isSongSpec(spec);
  const shownSpec = isSong && takeSeconds ? { ...spec, seconds: takeSeconds } : spec;

  return (
    <div className="rack">
      <Topbar bpm={spec.bpm} onBpmChange={patch.setField("bpm")} soundFont={soundFont}
        onNewTake={() => patch.setField("seed")(Math.floor(Math.random() * 999999))}
        status={generation.status} elapsed={generation.elapsed} onHelp={() => setShowHelp(true)} />

      <ToastStack toasts={toasts} onDismiss={dismissToast} />

      <TabBar tab={tab} onTab={openTab} />

      {/* Not on the Docs tab, which has nothing to save. The Song tab has its own
          Save, the song's: one Save on a screen. */}
      {tab !== "docs" && (
        <SongBar title={patch.title} onNew={patch.newPatch} onSave={tab === "song" ? null : () => setShowSave(true)}
          onHome={patch.goHome} onExport={patch.exportSettings}
          onImport={patch.importSettings} />
      )}

      <ListenDeck hidden={tab !== "listen"} generation={generation} demos={library.demos}
        currentDemo={patch.currentDemo} onPlayDemo={playDemo} onOpenDemo={openDemo} onHome={patch.goHome} />

      {tab === "library" && (
        <LibraryPage library={library} filter={libraryFilter} onFilterChange={setLibraryFilter}
          currentSong={patch.currentSong} currentDemo={patch.currentDemo} onOpenDemo={patch.loadDemo}
          onOpenSong={patch.loadSong}
          onOpenPreset={patch.loadPreset} pushToast={pushToast} />
      )}

      {tab === "editor" && (
        <EditorRack params={params} spec={shownSpec} isSong={isSong} idle={isSong ? {} : generation.idle} setField={patch.setField}
          view={rackView} onViewChange={setRackView} ctx={{
            vocab, preview,
            strike: (keys, count) => audition.play(strikeSpec(shownSpec, keys, count)),
            strikeError: audition.error,
            buildFirst: () => { const first = chordsFirst.current; chordsFirst.current = false; return first; },
          }} />
      )}

      {tab === "song" && (
        <SongEditor
          draft={patch.draft}
          source={spec.song_yaml || spec.song}
          onOpen={patch.openDraft}
          onEdit={patch.editDraft}
          take={generation.sections}
          vocab={vocab}
          params={params}
          rackMix={{ mix: spec.mix, panSpread: spec.pan_spread }}
          onPlay={playSong}
          onSave={patch.saveDraft}
          onExport={() => patch.exportSongFile(soundFont.font.id === DEFAULT_FONT.id ? null : soundFont.font.label)}
        />
      )}

      {tab === "docs" && <Docs spec={spec} isSong={isSong} setField={patch.setField} setTab={openTab} />}

      {showSave && (
        <SavePresetDialog spec={spec} onClose={() => setShowSave(false)}
          onSaved={(title) => { patch.markSaved(title); return library.refreshPresets(); }}
          pushToast={pushToast} />
      )}

      {showHelp && <ShortcutsDialog onClose={() => setShowHelp(false)} />}

      <Footer />
    </div>
  );
}
